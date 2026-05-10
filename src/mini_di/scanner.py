import importlib
import pkgutil

def scan_package(package_name: str) -> None:
    package = importlib.import_module(package_name)
    if not hasattr(package, "__path__"):
        return
    for _, modname, _ in pkgutil.walk_packages(
        package.__path__,
        prefix=f"{package_name}.",
    ):
        importlib.import_module(modname)