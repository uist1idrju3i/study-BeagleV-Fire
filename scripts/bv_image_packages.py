def manifest_packages(path):
    packages = set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        columns = line.split()
        if not columns:
            continue
        if len(columns) != 3:
            raise ValueError(f"{path}:{number}: expected a package, architecture, and version")
        packages.add(columns[0])
    if not packages:
        raise ValueError(f"{path}: image manifest has no packages")
    return packages


def compare_packages(dev_packages, release_packages):
    if dev_packages != release_packages:
        dev_only = ", ".join(sorted(dev_packages - release_packages)) or "none"
        release_only = ", ".join(sorted(release_packages - dev_packages)) or "none"
        raise ValueError(f"image packages differ: dev-only: {dev_only}; release-only: {release_only}")


def compare_manifests(dev, release):
    dev_packages, release_packages = manifest_packages(dev), manifest_packages(release)
    compare_packages(dev_packages, release_packages)
    print(f"Image manifests: dev and release contain the same {len(dev_packages)} packages")
