// SPDX-License-Identifier: MIT
#![cfg_attr(target_arch = "wasm32", no_std)]

#[cfg(target_arch = "wasm32")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    core::arch::wasm32::unreachable();
}

#[unsafe(no_mangle)]
pub extern "C" fn flip(active: i32) -> i32 {
    i32::from(active == 0)
}

#[unsafe(no_mangle)]
pub extern "C" fn finish(late: i64, elapsed: i64, period: i64) -> i64 {
    if late < 0 || elapsed < late || period < 1_000_000 {
        return -1;
    }
    let Some(missed) = elapsed.checked_div(period) else {
        return -1;
    };
    let bin = (late / 10_000).min(100);
    (missed << 7) | bin
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn toggle_and_classify_delays() {
        assert_eq!((flip(0), flip(1)), (1, 0));
        assert_eq!(finish(0, 0, 100_000_000), 0);
        assert_eq!(finish(20_005, 100_000_000, 100_000_000), 130);
        assert_eq!(finish(2_000_000, 3_000_000, 100_000_000), 100);
    }

    #[test]
    fn reject_inconsistent_timestamps_and_period() {
        assert_eq!(finish(-1, 0, 100_000_000), -1);
        assert_eq!(finish(1, 0, 100_000_000), -1);
        assert_eq!(finish(0, 0, 0), -1);
    }
}
