import os
import shutil
import sys
import tempfile
from typing import ClassVar

import humanize
import psutil
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Container
from textual.widgets import DataTable, Footer, Header

# The 'resource' module is POSIX-specific (Linux, macOS) and not available on Windows.
# We'll check for its availability and handle it gracefully.
try:
    import resource

    RESOURCE_AVAILABLE = True
except ImportError:
    RESOURCE_AVAILABLE = False


def get_rlimit(limit_name: str) -> tuple[int, int] | None:
    """Return a resource limit's soft and hard values, if supported."""
    if not RESOURCE_AVAILABLE:
        return None

    limit_id = getattr(resource, limit_name, None)
    if limit_id is None:
        return None

    try:
        return resource.getrlimit(limit_id)
    except (AttributeError, OSError, ValueError):
        return None


def get_os_info() -> list[tuple]:
    """
    Gathers various OS and filesystem configurations.

    Returns:
        A list of tuples, where each tuple contains the configuration name,
        its value, and a description.
    """
    info = [("", "CPU", "")]

    # --- Section: CPU Information ---
    physical_cores = psutil.cpu_count(logical=False)
    logical_cores = psutil.cpu_count(logical=True)
    info.append(
        (
            "CPU Physical Cores",
            str(physical_cores) if physical_cores is not None else "Unknown",
            "Number of physical CPU cores.",
        )
    )
    info.append(
        (
            "CPU Logical Processors",
            str(logical_cores) if logical_cores is not None else "Unknown",
            "Total number of CPU threads (hyper-threading).",
        )
    )

    # --- Section: Memory Information ---
    info.append(("", "Memory Information", ""))  # Section header
    virtual_mem = psutil.virtual_memory()
    info.append(
        (
            "Total RAM",
            humanize.naturalsize(virtual_mem.total, binary=True),
            "Total physical memory (RAM).",
        )
    )
    info.append(
        (
            "Available RAM",
            humanize.naturalsize(virtual_mem.available, binary=True),
            "Memory available for new processes without swapping.",
        )
    )
    swap_mem = psutil.swap_memory()
    info.append(
        (
            "Total Swap",
            humanize.naturalsize(swap_mem.total, binary=True),
            "Total swap space available on disk.",
        )
    )

    # --- Section: Process Resource Limits (POSIX-specific) ---
    info.append(("", "Process Resource Limits", ""))  # Section header
    if RESOURCE_AVAILABLE:
        # Helper to format resource limits, which can be -1 for "unlimited"
        def format_limit(value, formatter=None):
            if value in (-1, getattr(resource, "RLIM_INFINITY", -1)):
                return "Unlimited"
            return formatter(value) if formatter else f"{value:,}"

        # Max Open Files per process
        rlimit_nofile = get_rlimit("RLIMIT_NOFILE")
        if rlimit_nofile is None:
            info.append(
                (
                    "Max Open Files (Soft)",
                    "Not Available",
                    "The effective maximum number of open file descriptors per process.",
                )
            )
            info.append(
                (
                    "Max Open Files (Hard)",
                    "Not Available",
                    "The absolute upper bound for the soft limit, set by the root user.",
                )
            )
        else:
            soft, hard = rlimit_nofile
            info.append(
                (
                    "Max Open Files (Soft)",
                    format_limit(soft),
                    "The effective maximum number of open file descriptors per process.",
                )
            )
            info.append(
                (
                    "Max Open Files (Hard)",
                    format_limit(hard),
                    "The absolute upper bound for the soft limit, set by the root user.",
                )
            )

        # Stack Size per process
        rlimit_stack = get_rlimit("RLIMIT_STACK")
        if rlimit_stack is None:
            info.append(
                (
                    "Stack Size (Soft)",
                    "Not Available",
                    "The effective maximum process stack size.",
                )
            )
            info.append(
                (
                    "Stack Size (Hard)",
                    "Not Available",
                    "The absolute upper bound for the stack size.",
                )
            )
        else:
            soft, hard = rlimit_stack
            info.append(
                (
                    "Stack Size (Soft)",
                    format_limit(soft, lambda v: humanize.naturalsize(v, binary=True)),
                    "The effective maximum process stack size.",
                )
            )
            info.append(
                (
                    "Stack Size (Hard)",
                    format_limit(hard, lambda v: humanize.naturalsize(v, binary=True)),
                    "The absolute upper bound for the stack size.",
                )
            )

        # Max Processes per user
        rlimit_nproc = get_rlimit("RLIMIT_NPROC")
        if rlimit_nproc is None:
            info.append(
                (
                    "Max Processes (Soft)",
                    "Not Available",
                    "The effective maximum number of processes a user can create.",
                )
            )
        else:
            soft = rlimit_nproc[0]
            info.append(
                (
                    "Max Processes (Soft)",
                    format_limit(soft),
                    "The effective maximum number of processes a user can create.",
                )
            )

        # Virtual Memory (Address Space) Limit
        rlimit_as = get_rlimit("RLIMIT_AS")
        if rlimit_as is None:
            info.append(
                (
                    "Virtual Memory (Soft)",
                    "Not Available",
                    "The effective max virtual memory (address space) a process can use.",
                )
            )
        else:
            soft = rlimit_as[0]
            info.append(
                (
                    "Virtual Memory (Soft)",
                    format_limit(soft, lambda v: humanize.naturalsize(v, binary=True)),
                    "The effective max virtual memory (address space) a process can use.",
                )
            )

        # CPU Time Limit
        rlimit_cpu = get_rlimit("RLIMIT_CPU")
        if rlimit_cpu is None:
            info.append(
                (
                    "CPU Time (Soft)",
                    "Not Available",
                    "The max CPU time a process can consume before being sent a signal.",
                )
            )
        else:
            soft = rlimit_cpu[0]
            info.append(
                (
                    "CPU Time (Soft)",
                    format_limit(soft, humanize.naturaldelta),
                    "The max CPU time a process can consume before being sent a signal.",
                )
            )

    else:
        info.append(
            (
                "Resource Limits",
                "Not Available",
                "The 'resource' module is not available on this OS (e.g., Windows).",
            )
        )

    # --- Section: Filesystem Limits ---
    info.append(("", "Filesystem Limits", ""))  # Section header
    path = "/" if sys.platform != "win32" else "C:\\"
    try:
        max_filename = os.pathconf(path, "PC_NAME_MAX")
        info.append(
            (
                "Max Filename Length",
                "Unlimited" if max_filename == -1 else f"{max_filename} characters",
                f"For the filesystem at '{path}'.",
            )
        )
    except (OSError, AttributeError, ValueError):
        info.append(
            (
                "Max Filename Length",
                "Not Available",
                "Could not be determined for this filesystem.",
            )
        )

    try:
        max_path = os.pathconf(path, "PC_PATH_MAX")
        info.append(
            (
                "Max Path Length",
                "Unlimited" if max_path == -1 else f"{max_path} characters",
                f"For the filesystem at '{path}'.",
            )
        )
    except (OSError, AttributeError, ValueError):
        info.append(
            (
                "Max Path Length",
                "Not Available",
                "Could not be determined for this filesystem.",
            )
        )

    # --- Section: Filesystem Permissions ---
    info.append(("", "Filesystem Permissions", ""))

    paths_to_check = {
        "Home Directory": os.path.expanduser("~"),
        "Current Directory": os.getcwd(),
        "Temp Directory": tempfile.gettempdir(),
        "Root Directory": "/" if sys.platform != "win32" else "C:\\",
    }

    if sys.platform != "win32":
        paths_to_check["/etc (Config)"] = "/etc"
        paths_to_check["/var/log (Logs)"] = "/var/log"

    for name, path_val in paths_to_check.items():
        if not os.path.exists(path_val):
            info.append((name, "Not Found", path_val))
            continue

        perms = []
        if os.access(path_val, os.R_OK):
            perms.append("Read")
        if os.access(path_val, os.W_OK):
            perms.append("Write")
        if os.access(path_val, os.X_OK):
            perms.append("Execute")

        access_str = ", ".join(perms) if perms else "No Access"
        info.append((name, access_str, path_val))

    # --- Section: Disk and Inode Information ---
    info.append(("", "Mounted Filesystems", ""))  # Section header
    processed_devices = set()
    for part in psutil.disk_partitions():
        if (
            "loop" in part.device
            or "squashfs" in part.fstype
            or not os.path.exists(part.mountpoint)
        ):
            continue
        if part.device in processed_devices:
            continue
        processed_devices.add(part.device)

        try:
            usage = shutil.disk_usage(part.mountpoint)
            info.append(
                (
                    f"Disk: {part.mountpoint}",
                    f"{humanize.naturalsize(usage.total)} Total, {humanize.naturalsize(usage.free)} Free",
                    f"Device: {part.device}",
                )
            )
        except OSError as e:
            info.append(
                (
                    f"Disk: {part.mountpoint}",
                    f"Error: {e.strerror}",
                    f"Device: {part.device}",
                )
            )

        if hasattr(os, "statvfs"):
            try:
                stats = os.statvfs(part.mountpoint)
                total_inodes = stats.f_files
                free_inodes = stats.f_ffree
                if total_inodes > 0:
                    info.append(
                        (
                            f"Inodes: {part.mountpoint}",
                            f"{humanize.intcomma(total_inodes)} Total, {humanize.intcomma(free_inodes)} Free",
                            f"Filesystem type: {part.fstype}",
                        )
                    )
            except OSError as e:
                info.append(
                    (
                        f"Inodes: {part.mountpoint}",
                        f"Error: {e.strerror}",
                        f"Filesystem type: {part.fstype}",
                    )
                )

    return info


class LimitsApp(App):
    """A Textual application to display OS configurations."""

    TITLE = "OS Limits Viewer"
    SUB_TITLE = "Displays key OS and filesystem limits"
    CSS_PATH = "limits.tcss"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
    ]

    def compose(self) -> ComposeResult:
        """Create child widgets for the app."""
        yield Header()
        with Container():
            yield DataTable(id="os_info_table")
        yield Footer()

    def on_mount(self) -> None:
        """Called when the app is mounted to populate the table."""
        self.populate_table()

    def action_refresh(self) -> None:
        """Called when the user presses the 'r' key to refresh data."""
        self.populate_table()

    def populate_table(self) -> None:
        """Gathers data and populates the DataTable widget."""
        table = self.query_one(DataTable)
        table.clear()  # Clear previous data on refresh
        if not table.columns:
            table.add_columns("Configuration", "Value", "Description")
            table.cursor_type = "row"
            table.zebra_stripes = True

        os_info = get_os_info()
        for item in os_info:
            if item[1] in (
                "CPU",
                "Memory Information",
                "Process Resource Limits",
                "Filesystem Limits",
                "Filesystem Permissions",
                "Mounted Filesystems",
            ):
                table.add_row()
            table.add_row(*item)


if __name__ == "__main__":
    app = LimitsApp()
    app.run()
