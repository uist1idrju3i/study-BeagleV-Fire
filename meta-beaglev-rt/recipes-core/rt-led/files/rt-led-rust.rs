// SPDX-License-Identifier: MIT
#[cfg(not(feature = "wasmi"))]
#[path = "rt-led-cycle.rs"]
mod cycle;

use std::{
    env,
    ffi::{CString, c_char, c_void},
    fs::{self, File, OpenOptions},
    io::{self, BufWriter, Write},
    os::unix::{ffi::OsStrExt, fs::OpenOptionsExt},
    path::{Path, PathBuf},
    ptr::{self, NonNull},
    sync::atomic::{AtomicBool, Ordering::Relaxed},
};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const NS_PER_MS: i64 = 1_000_000;
const NS_PER_SEC: i64 = 1_000_000_000;
const BIN_NS: i64 = 10_000;
const BINS: usize = 101;
const CAPACITY: usize = 4096;
const CHIP: &str = "/dev/bv_rt_led_gpio";
const GPIOD_LINE_DIRECTION_OUTPUT: i32 = 3;

fn arithmetic_error() -> io::Error {
    io::Error::other("RT LED time or counter overflow")
}

#[cfg(not(feature = "wasmi"))]
const VARIANT: &str = "beaglev-rt-led-unpinned-rust";
#[cfg(feature = "wasmi")]
const VARIANT: &str = "beaglev-rt-led-unpinned-wasmi";
#[cfg(not(feature = "wasmi"))]
const LINE: (u32, &std::ffi::CStr) = (3, c"P8_PIN6_USER_LED_3");
#[cfg(feature = "wasmi")]
const LINE: (u32, &std::ffi::CStr) = (4, c"P8_PIN7_USER_LED_4");

#[link(name = "gpiod")]
unsafe extern "C" {
    fn gpiod_chip_open(path: *const c_char) -> *mut c_void;
    fn gpiod_chip_close(obj: *mut c_void);
    fn gpiod_chip_get_line_offset_from_name(obj: *mut c_void, name: *const c_char) -> i32;
    fn gpiod_line_settings_new() -> *mut c_void;
    fn gpiod_line_settings_free(obj: *mut c_void);
    fn gpiod_line_settings_set_direction(obj: *mut c_void, direction: i32) -> i32;
    fn gpiod_line_config_new() -> *mut c_void;
    fn gpiod_line_config_free(obj: *mut c_void);
    fn gpiod_line_config_add_line_settings(
        obj: *mut c_void,
        offsets: *const u32,
        count: usize,
        settings: *mut c_void,
    ) -> i32;
    fn gpiod_request_config_new() -> *mut c_void;
    fn gpiod_request_config_free(obj: *mut c_void);
    fn gpiod_request_config_set_consumer(obj: *mut c_void, name: *const c_char);
    fn gpiod_chip_request_lines(
        chip: *mut c_void,
        request: *mut c_void,
        lines: *mut c_void,
    ) -> *mut c_void;
    fn gpiod_line_request_set_value(obj: *mut c_void, offset: u32, value: i32) -> i32;
    fn gpiod_line_request_release(obj: *mut c_void);
}

#[link(name = "systemd")]
unsafe extern "C" {
    fn sd_watchdog_enabled(unset: i32, usec: *mut u64) -> i32;
    fn sd_notify(unset: i32, state: *const c_char) -> i32;
}

fn checked(value: i32) -> io::Result<i32> {
    if value < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(value)
    }
}

struct GpioObject(NonNull<c_void>, unsafe extern "C" fn(*mut c_void));

impl GpioObject {
    fn new(ptr: *mut c_void, release: unsafe extern "C" fn(*mut c_void)) -> io::Result<Self> {
        NonNull::new(ptr)
            .map(|p| Self(p, release))
            .ok_or_else(io::Error::last_os_error)
    }

    fn ptr(&self) -> *mut c_void {
        self.0.as_ptr()
    }
}

impl Drop for GpioObject {
    fn drop(&mut self) {
        unsafe { (self.1)(self.ptr()) };
    }
}

struct Led(GpioObject);

impl Led {
    fn request(path: &Path) -> Result<Self> {
        let path = CString::new(path.as_os_str().as_bytes())?;
        let consumer = CString::new(VARIANT)?;
        unsafe {
            let chip = GpioObject::new(gpiod_chip_open(path.as_ptr()), gpiod_chip_close)?;
            if u32::try_from(gpiod_chip_get_line_offset_from_name(
                chip.ptr(),
                LINE.1.as_ptr(),
            ))
            .ok()
                != Some(LINE.0)
            {
                return Err("unexpected GPIO line name or offset".into());
            }
            let settings = GpioObject::new(gpiod_line_settings_new(), gpiod_line_settings_free)?;
            let lines = GpioObject::new(gpiod_line_config_new(), gpiod_line_config_free)?;
            let request = GpioObject::new(gpiod_request_config_new(), gpiod_request_config_free)?;
            gpiod_request_config_set_consumer(request.ptr(), consumer.as_ptr());
            checked(gpiod_line_settings_set_direction(
                settings.ptr(),
                GPIOD_LINE_DIRECTION_OUTPUT,
            ))?;
            checked(gpiod_line_config_add_line_settings(
                lines.ptr(),
                &LINE.0,
                1,
                settings.ptr(),
            ))?;
            Ok(Self(GpioObject::new(
                gpiod_chip_request_lines(chip.ptr(), request.ptr(), lines.ptr()),
                gpiod_line_request_release,
            )?))
        }
    }

    fn set(&self, value: i32) -> io::Result<()> {
        checked(unsafe { gpiod_line_request_set_value(self.0.ptr(), LINE.0, value) }).map(|_| ())
    }
}

impl Drop for Led {
    fn drop(&mut self) {
        let _ = self.set(0);
    }
}

#[cfg(not(feature = "wasmi"))]
struct Engine;

#[cfg(not(feature = "wasmi"))]
impl Engine {
    fn new(_: &Path) -> Result<Self> {
        Ok(Self)
    }
    fn flip(&mut self, active: i32) -> Result<i32> {
        Ok(cycle::flip(active))
    }
    fn finish(&mut self, late: i64, elapsed: i64, period: i64) -> Result<i64> {
        Ok(cycle::finish(late, elapsed, period))
    }
}

#[cfg(feature = "wasmi")]
struct Engine {
    store: wasmi::Store<()>,
    flip: wasmi::TypedFunc<i32, i32>,
    finish: wasmi::TypedFunc<(i64, i64, i64), i64>,
}

#[cfg(feature = "wasmi")]
impl Engine {
    fn new(path: &Path) -> Result<Self> {
        let engine = wasmi::Engine::default();
        let module = wasmi::Module::new(&engine, fs::read(path)?)?;
        let mut store = wasmi::Store::new(&engine, ());
        let instance = wasmi::Linker::new(&engine).instantiate_and_start(&mut store, &module)?;
        let flip = instance.get_typed_func(&store, "flip")?;
        let finish = instance.get_typed_func(&store, "finish")?;
        let mut this = Self {
            store,
            flip,
            finish,
        };
        if this.flip(0)? != 1 || this.finish(0, 0, 100 * NS_PER_MS)? != 0 {
            return Err("unexpected RT LED Wasm self-test result".into());
        }
        Ok(this)
    }

    fn flip(&mut self, active: i32) -> Result<i32> {
        Ok(self.flip.call(&mut self.store, active)?)
    }

    fn finish(&mut self, late: i64, elapsed: i64, period: i64) -> Result<i64> {
        Ok(self.finish.call(&mut self.store, (late, elapsed, period))?)
    }
}

struct Options {
    chip: PathBuf,
    dir: PathBuf,
    wasm: PathBuf,
    iterations: u64,
    simulate: bool,
}

fn options() -> Result<Option<Options>> {
    let mut args = env::args_os().skip(1);
    let mut opts = Options {
        chip: CHIP.into(),
        dir: Path::new("/run").join(VARIANT),
        wasm: PathBuf::new(),
        iterations: 0,
        simulate: false,
    };
    while let Some(option) = args.next() {
        match option.to_str() {
            Some("--help") => return Ok(None),
            Some("--simulate") => opts.simulate = true,
            Some(key @ ("--chip" | "--csv-dir" | "--wasm" | "--iterations")) => {
                let value = args
                    .next()
                    .filter(|arg| !arg.is_empty())
                    .ok_or("missing option value")?;
                match key {
                    "--chip" => opts.chip = value.into(),
                    "--csv-dir" => opts.dir = value.into(),
                    "--wasm" => opts.wasm = value.into(),
                    _ => {
                        opts.iterations =
                            value.to_str().ok_or("invalid iteration count")?.parse()?
                    }
                }
            }
            _ => return Err("unknown option; use --help".into()),
        }
    }
    if opts.simulate && opts.iterations == 0 {
        return Err("--simulate requires a nonzero --iterations".into());
    }
    Ok(Some(opts))
}

static STOP: AtomicBool = AtomicBool::new(false);
extern "C" fn stop(_: i32) {
    STOP.store(true, Relaxed);
}

fn setup_signals() -> io::Result<()> {
    unsafe {
        let mut action: libc::sigaction = std::mem::zeroed();
        action.sa_sigaction = stop as *const () as usize;
        libc::sigemptyset(&mut action.sa_mask);
        checked(libc::sigaction(libc::SIGINT, &action, ptr::null_mut()))?;
        checked(libc::sigaction(libc::SIGTERM, &action, ptr::null_mut()))?;
    }
    Ok(())
}

fn now_ns() -> io::Result<i64> {
    let mut time = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    checked(unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut time) })?;
    time.tv_sec
        .checked_mul(NS_PER_SEC)
        .and_then(|secs| secs.checked_add(time.tv_nsec))
        .ok_or_else(arithmetic_error)
}

fn sleep_until(ns: i64) -> io::Result<()> {
    let time = libc::timespec {
        tv_sec: ns / NS_PER_SEC,
        tv_nsec: ns % NS_PER_SEC,
    };
    loop {
        match unsafe {
            libc::clock_nanosleep(
                libc::CLOCK_MONOTONIC,
                libc::TIMER_ABSTIME,
                &time,
                ptr::null_mut(),
            )
        } {
            0 => return Ok(()),
            libc::EINTR if !STOP.load(Relaxed) => (),
            libc::EINTR => return Ok(()),
            errno => return Err(io::Error::from_raw_os_error(errno)),
        }
    }
}

#[derive(Clone, Copy, Default)]
struct Sample(i64, i64, i64, i64);

struct Metrics {
    rows: Vec<Sample>,
    bins: [u64; BINS],
    total: usize,
}

impl Metrics {
    fn new() -> Self {
        Self {
            rows: vec![Sample::default(); CAPACITY],
            bins: [0; BINS],
            total: 0,
        }
    }

    fn record(&mut self, sample: Sample, bin: usize) -> io::Result<()> {
        let total = self.total.checked_add(1).ok_or_else(arithmetic_error)?;
        let row = self
            .rows
            .get_mut(self.total % CAPACITY)
            .ok_or_else(arithmetic_error)?;
        let count = self
            .bins
            .get_mut(bin)
            .ok_or_else(|| io::Error::other("invalid histogram bin"))?;
        *count = count.checked_add(1).ok_or_else(arithmetic_error)?;
        *row = sample;
        self.total = total;
        Ok(())
    }

    fn export(&self, dir: &Path) -> io::Result<()> {
        let samples = CsvStage::new(dir, "samples", |f| {
            writeln!(f, "deadline_ns,late_ns,work_ns,missed")?;
            for i in self.total.saturating_sub(CAPACITY)..self.total {
                let Sample(deadline, late, work, missed) =
                    self.rows.get(i % CAPACITY).ok_or_else(arithmetic_error)?;
                writeln!(f, "{deadline},{late},{work},{missed}")?;
            }
            Ok(())
        })?;
        let histogram = CsvStage::new(dir, "histogram", |f| {
            writeln!(f, "bin_start_ns,bin_end_ns,count")?;
            let mut start = 0i64;
            for (i, count) in self.bins.iter().enumerate() {
                if i == BINS.saturating_sub(1) {
                    writeln!(f, "{start},,{count}")?;
                } else {
                    let end = start.checked_add(BIN_NS).ok_or_else(arithmetic_error)?;
                    writeln!(f, "{start},{end},{count}")?;
                    start = end;
                }
            }
            Ok(())
        })?;
        samples.publish()?;
        histogram.publish()
    }
}

struct CsvStage {
    temp: PathBuf,
    target: PathBuf,
}

impl CsvStage {
    fn new(
        dir: &Path,
        name: &str,
        write_rows: impl FnOnce(&mut BufWriter<File>) -> io::Result<()>,
    ) -> io::Result<Self> {
        let temp = dir.join(format!(".{name}.{:06x}", std::process::id()));
        let file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&temp)?;
        let stage = Self {
            temp,
            target: dir.join(format!("{name}.csv")),
        };
        let mut writer = BufWriter::new(file);
        write_rows(&mut writer)?;
        writer.flush()?;
        writer.get_ref().sync_all()?;
        Ok(stage)
    }

    fn publish(self) -> io::Result<()> {
        fs::rename(&self.temp, &self.target)
    }
}

impl Drop for CsvStage {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.temp);
    }
}

fn run_cycles(
    opts: &Options,
    engine: &mut Engine,
    led: Option<&Led>,
    metrics: &mut Metrics,
) -> Result<()> {
    let mut usec = 0_u64;
    let watchdog = unsafe { sd_watchdog_enabled(0, &mut usec) };
    if watchdog < 0 {
        return Err(io::Error::from_raw_os_error(
            watchdog.checked_neg().ok_or_else(arithmetic_error)?,
        )
        .into());
    }
    let interval = i64::try_from(usec).unwrap_or(i64::MAX).saturating_mul(500);
    let period = 100 * NS_PER_MS;
    let mut deadline = now_ns()?.checked_add(period).ok_or_else(arithmetic_error)?;
    let mut next_notify = deadline;
    let mut active = 0;
    let mut i = 0u64;
    while !STOP.load(Relaxed) && (opts.iterations == 0 || i < opts.iterations) {
        sleep_until(deadline)?;
        if STOP.load(Relaxed) {
            break;
        }
        let start = now_ns()?;
        let late = start
            .checked_sub(deadline)
            .ok_or_else(arithmetic_error)?
            .max(0);
        active = engine.flip(active)?;
        if !matches!(active, 0 | 1) {
            return Err("invalid LED state".into());
        }
        if let Some(led) = led {
            led.set(active)?;
        }
        let end = now_ns()?;
        let elapsed = end.checked_sub(deadline).ok_or_else(arithmetic_error)?;
        let result = engine.finish(late, elapsed, period)?;
        let bin = usize::try_from(result & 127)?;
        if result < 0 || bin >= BINS {
            return Err("invalid cycle result".into());
        }
        let missed = result >> 7;
        let work = end.checked_sub(start).ok_or_else(arithmetic_error)?;
        metrics.record(Sample(deadline, late, work, missed), bin)?;
        deadline = missed
            .checked_add(1)
            .and_then(|cycles| cycles.checked_mul(period))
            .and_then(|offset| deadline.checked_add(offset))
            .ok_or_else(arithmetic_error)?;
        if i == 0 {
            notify(c"READY=1")?;
        }
        if watchdog > 0 && end >= next_notify {
            notify(c"WATCHDOG=1")?;
            next_notify = end.saturating_add(interval);
        }
        i = i.checked_add(1).ok_or_else(arithmetic_error)?;
    }
    Ok(())
}

fn notify(state: &std::ffi::CStr) -> io::Result<()> {
    let result = unsafe { sd_notify(0, state.as_ptr()) };
    if result < 0 {
        Err(io::Error::from_raw_os_error(
            result.checked_neg().ok_or_else(arithmetic_error)?,
        ))
    } else {
        Ok(())
    }
}

fn run() -> Result<()> {
    let Some(opts) = options()? else {
        println!(
            "Usage: {VARIANT} [--chip PATH] [--csv-dir DIR] [--wasm PATH] [--iterations N] [--simulate]"
        );
        return Ok(());
    };
    setup_signals()?;
    fs::create_dir_all(&opts.dir)?;
    let mut engine = Engine::new(&opts.wasm)?;
    let led = if opts.simulate {
        None
    } else {
        Some(Led::request(&opts.chip)?)
    };
    let mut metrics = Metrics::new();
    if !opts.simulate {
        checked(unsafe { libc::mlockall(libc::MCL_CURRENT | libc::MCL_FUTURE) })?;
        checked(unsafe {
            libc::sched_setscheduler(
                0,
                libc::SCHED_FIFO,
                &libc::sched_param { sched_priority: 80 },
            )
        })?;
    }
    let result = run_cycles(&opts, &mut engine, led.as_ref(), &mut metrics);
    if !opts.simulate {
        checked(unsafe {
            libc::sched_setscheduler(
                0,
                libc::SCHED_OTHER,
                &libc::sched_param { sched_priority: 0 },
            )
        })?;
        checked(unsafe { libc::munlockall() })?;
    }
    drop(led);
    let exported = metrics.export(&opts.dir);
    result?;
    exported?;
    Ok(())
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{VARIANT}: {error}");
            std::process::ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn records_samples_and_preserves_metrics_on_error() -> io::Result<()> {
        let mut metrics = Metrics::new();
        let sample = Sample(100_000_000, 0, 0, 0);
        assert_eq!(metrics.total, 0);
        assert_eq!(metrics.bins.iter().sum::<u64>(), 0);
        assert!(metrics.record(sample, BINS).is_err());
        assert_eq!(metrics.total, 0);
        assert_eq!(metrics.bins.iter().sum::<u64>(), 0);
        metrics.record(sample, 0)?;
        assert_eq!(metrics.total, 1);
        assert_eq!(metrics.rows.first().map(|row| row.0), Some(sample.0));
        assert_eq!(metrics.bins.first(), Some(&1));
        metrics.total = usize::MAX;
        assert!(metrics.record(sample, 0).is_err());
        assert_eq!(metrics.bins.first(), Some(&1));
        Ok(())
    }
}
