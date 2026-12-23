"""Tkinter front end for the first Sagittarius A* installer step.

Run from this folder with: py -3.14-64 installer_gui.py
The no-Python case downloads and installs the pinned official Python release.
"""

from __future__ import annotations

import hashlib
import platform
import subprocess
import threading
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.request import urlopen

import installer as environment


PYTHON_INSTALLER_URL = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-amd64.exe"
PYTHON_INSTALLER_SHA256 = "6151191bc5710e215e92edd214056313415330105e563c8028b78054539dabae"
PROJECT_ARCHIVE_URL = "https://github.com/Ameen04etc/ProjectSagittariusAstar/archive/refs/heads/main.zip"
PROJECT_REQUIREMENTS = (
    "PySide6==6.11.1",
    "shiboken6==6.11.1",
    "numpy==2.4.6",
    "numba==0.65.1",
    "opencv-python==4.13.0.92",
    "tree-sitter==0.26.0",
    "tree-sitter-python==0.25.0",
)


class InstallerWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Sagittarius A* Setup")
        root.geometry("650x560")
        root.minsize(560, 500)

        self.candidates = environment.python_candidates()
        self.compatible: list[tuple[Path, str, int]] = []
        self.selected_python: tuple[Path, str, int] | None = None
        self.install_dir = environment.DEFAULT_INSTALL_DIR
        self.project_dir = Path.home() / "Documents" / "Sagittarius A App"
        self.busy = False
        self.environment_choice = tk.StringVar(value="venv")

        self._inspect_candidates()
        self._build_ui()
        self._set_mode()

    def _inspect_candidates(self) -> None:
        if platform.system() != "Windows":
            return
        for path in self.candidates:
            details = environment.inspect_python(path)
            if details is None:
                continue
            version, bits, _machine = details
            if tuple(map(int, version.split(".")[:2])) == environment.TARGET_MAJOR_MINOR and bits == environment.TARGET_BITS:
                self.compatible.append((path, version, bits))

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Sagittarius A* Setup", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Step 1 of setup: check Windows and choose a Python interpreter.",
            wraplength=600,
        ).pack(anchor="w", pady=(4, 14))

        system_box = ttk.LabelFrame(outer, text="Computer", padding=10)
        system_box.pack(fill="x")
        ttk.Label(system_box, text=f"Operating system: {platform.system()} {platform.release()}").pack(anchor="w")
        ttk.Label(system_box, text=f"Device architecture: {platform.machine() or 'unknown'}").pack(anchor="w")
        ttk.Label(system_box, text=f"Required Python: 3.14, 64-bit").pack(anchor="w")

        environment_box = ttk.LabelFrame(outer, text="How should project packages be installed?", padding=8)
        environment_box.pack(fill="x", pady=(10, 0))
        ttk.Radiobutton(
            environment_box,
            text="In a project virtual environment (recommended)",
            variable=self.environment_choice,
            value="venv",
        ).pack(anchor="w")
        ttk.Radiobutton(
            environment_box,
            text="In the selected Python installation (global)",
            variable=self.environment_choice,
            value="global",
        ).pack(anchor="w")

        self.status = tk.StringVar()
        ttk.Label(outer, textvariable=self.status, font=("Segoe UI", 10, "bold"), wraplength=600).pack(anchor="w", pady=(14, 6))

        self.py_box = ttk.LabelFrame(outer, text="Compatible Python installations", padding=8)
        self.py_box.pack(fill="both", expand=True)
        self.py_list = tk.Listbox(self.py_box, height=5, exportselection=False)
        self.py_list.pack(fill="both", expand=True)
        self.py_list.bind("<<ListboxSelect>>", self._on_select)

        self.install_box = ttk.LabelFrame(outer, text="Python install folder", padding=8)
        self.install_box.pack(fill="x", pady=(10, 0))
        row = ttk.Frame(self.install_box)
        row.pack(fill="x")
        self.path_var = tk.StringVar(value=str(self.install_dir))
        self.path_entry = ttk.Entry(row, textvariable=self.path_var)
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.browse_button = ttk.Button(row, text="Browse…", command=self._browse)
        self.browse_button.pack(side="left", padx=(8, 0))

        self.project_box = ttk.LabelFrame(outer, text="Sagittarius A* app folder", padding=8)
        self.project_box.pack(fill="x", pady=(10, 0))
        project_row = ttk.Frame(self.project_box)
        project_row.pack(fill="x")
        self.project_path_var = tk.StringVar(value=str(self.project_dir))
        self.project_path_entry = ttk.Entry(project_row, textvariable=self.project_path_var)
        self.project_path_entry.pack(side="left", fill="x", expand=True)
        self.project_browse_button = ttk.Button(project_row, text="Browse…", command=self._browse_project)
        self.project_browse_button.pack(side="left", padx=(8, 0))
        ttk.Label(
            self.project_box,
            text="The chosen folder must be empty or not exist yet.",
            wraplength=600,
        ).pack(anchor="w", pady=(5, 0))

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(14, 0))
        self.continue_button = ttk.Button(buttons, text="Continue", command=self._continue)
        self.continue_button.pack(side="right")
        ttk.Button(buttons, text="Close", command=self.root.destroy).pack(side="right", padx=(0, 8))
        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.detail = tk.StringVar(value="")
        self.detail_label = ttk.Label(outer, textvariable=self.detail, wraplength=600)

    def _set_mode(self) -> None:
        if platform.system() != "Windows":
            self.status.set("This first setup screen currently supports Windows only.")
            self.py_box.pack_forget()
            self.install_box.pack_forget()
            self.continue_button.configure(state="disabled")
            return

        self.py_list.delete(0, tk.END)
        if len(self.compatible) == 1:
            self.selected_python = self.compatible[0]
            self.py_list.insert(tk.END, self._format(self.compatible[0]))
            self.py_list.selection_set(0)
            self.status.set("One compatible Python was found and selected automatically.")
            self.install_box.pack_forget()
        elif len(self.compatible) > 1:
            self.status.set("Several compatible Pythons were found. Select the one this project should use.")
            for item in self.compatible:
                self.py_list.insert(tk.END, self._format(item))
            self.install_box.pack_forget()
        else:
            self.status.set("No compatible Python was found. Choose where Python 3.14 64-bit should be installed.")
            self.py_box.pack_forget()

    @staticmethod
    def _format(item: tuple[Path, str, int]) -> str:
        path, version, bits = item
        return f"Python {version} ({bits}-bit) — {path}"

    def _on_select(self, _event: object) -> None:
        selection = self.py_list.curselection()
        if selection:
            self.selected_python = self.compatible[selection[0]]

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(
            parent=self.root,
            title="Choose where Python should be installed",
            initialdir=self.path_var.get() or str(Path.home()),
            mustexist=False,
        )
        if chosen:
            self.path_var.set(chosen)

    def _browse_project(self) -> None:
        chosen = filedialog.askdirectory(
            parent=self.root,
            title="Choose an existing folder for Sagittarius A*",
            initialdir=str(Path(self.project_path_var.get()).expanduser().parent),
            mustexist=True,
        )
        if chosen:
            self.project_path_var.set(chosen)

    def _continue(self) -> None:
        if self.busy:
            return
        if self.selected_python is not None:
            entered_project_dir = self.project_path_var.get().strip()
            if not entered_project_dir:
                messagebox.showinfo("Choose a folder", "Enter or browse to the app installation folder.", parent=self.root)
                return
            self.project_dir = Path(entered_project_dir).expanduser()
            if self.project_dir.exists() and (not self.project_dir.is_dir() or any(self.project_dir.iterdir())):
                messagebox.showerror(
                    "Choose an empty folder",
                    "The app folder already contains files. Choose an empty folder or a new folder so existing files are not overwritten.",
                    parent=self.root,
                )
                return
            self._start_project_install()
        elif self.compatible:
            if self.selected_python is None:
                messagebox.showinfo("Choose Python", "Select one of the compatible Python installations first.", parent=self.root)
                return
        else:
            chosen = self.path_var.get().strip()
            if not chosen:
                messagebox.showinfo("Choose a folder", "Enter or browse to a Python install folder.", parent=self.root)
                return
            self.install_dir = Path(chosen).expanduser()
            if platform.machine().upper() not in {"AMD64", "X86_64"}:
                messagebox.showerror(
                    "Device not supported yet",
                    "This project currently needs 64-bit x86 Python because it includes x64 native files. This installer step does not support installing Python for this device architecture.",
                    parent=self.root,
                )
                return
            if self.install_dir.exists() and any(self.install_dir.iterdir()):
                messagebox.showerror(
                    "Choose an empty folder",
                    "The selected folder already contains files. Choose an empty folder so Python does not overwrite another installation.",
                    parent=self.root,
                )
                return
            self._start_python_install()

    def _start_project_install(self) -> None:
        self.install_mode = self.environment_choice.get()
        self.busy = True
        self.continue_button.configure(state="disabled")
        self.project_path_entry.configure(state="disabled")
        self.project_browse_button.configure(state="disabled")
        self.detail.set("Getting the app files ready…")
        self.detail_label.pack(anchor="w", pady=(10, 0))
        self.progress.pack(fill="x", pady=(8, 0))
        self.progress.start(12)
        threading.Thread(target=self._project_install_worker, daemon=True).start()

    def _project_install_worker(self) -> None:
        try:
            self.project_dir.mkdir(parents=True, exist_ok=True)
            archive_path = Path.home() / "AppData" / "Local" / "Temp" / "sagittarius-project-main.zip"
            self.root.after(0, lambda: self.detail.set("Downloading Sagittarius A* source files…"))
            with urlopen(PROJECT_ARCHIVE_URL, timeout=60) as response, archive_path.open("wb") as output:
                while True:
                    block = response.read(1024 * 512)
                    if not block:
                        break
                    output.write(block)

            self.root.after(0, lambda: self.detail.set("Unpacking the project files…"))
            extracted_count = 0
            with zipfile.ZipFile(archive_path) as archive:
                members = [item for item in archive.infolist() if not item.is_dir()]
                top_level = "ProjectSagittariusAstar-main/"
                for item in members:
                    if not item.filename.startswith(top_level):
                        continue
                    relative = Path(item.filename[len(top_level):])
                    target = (self.project_dir / relative).resolve()
                    if self.project_dir.resolve() not in target.parents:
                        raise RuntimeError("The downloaded archive contains an unsafe file path.")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(item) as source, target.open("wb") as destination:
                        destination.write(source.read())
                    extracted_count += 1

            requirements_path = self.project_dir / "requirements.txt"
            if not requirements_path.is_file():
                requirements_path.write_text("\n".join(PROJECT_REQUIREMENTS) + "\n", encoding="utf-8")

            if not extracted_count:
                raise RuntimeError("The GitHub archive did not contain project files in the expected folder.")
            base_python = self.selected_python[0]
            if self.install_mode == "venv":
                python_command = self.project_dir / ".venv" / "Scripts" / "python.exe"
                if not python_command.exists():
                    self.root.after(0, lambda: self.detail.set("Creating the project virtual environment…"))
                    self._run_command([str(base_python), "-m", "venv", str(self.project_dir / ".venv")])
            else:
                python_command = base_python

            self.root.after(0, lambda: self.detail.set("Installing the Python requirements…"))
            self._run_command([str(python_command), "-m", "pip", "install", "-r", str(requirements_path)])
            self.root.after(0, self._project_install_finished)
        except Exception as exc:
            self.root.after(0, lambda error=str(exc): self._project_install_failed(error))

    @staticmethod
    def _run_command(command: list[str]) -> None:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=1800)
        if result.returncode != 0:
            output = (result.stdout + "\n" + result.stderr).strip()
            raise RuntimeError(output[-5000:] or f"Command failed with exit code {result.returncode}.")

    def _project_install_finished(self) -> None:
        self._stop_progress()
        if self.install_mode == "venv":
            env_text = f"virtual environment: {self.project_dir / '.venv'}"
        else:
            env_text = f"global Python: {self.selected_python[0]}"
        self.detail.set(f"Sagittarius A* files and Python requirements are installed in {self.project_dir}")
        messagebox.showinfo(
            "App files installed",
            f"Project folder:\n{self.project_dir}\n\nPackages installed using {env_text}.",
            parent=self.root,
        )

    def _project_install_failed(self, message: str) -> None:
        self._stop_progress()
        self.continue_button.configure(state="normal")
        self.project_path_entry.configure(state="normal")
        self.project_browse_button.configure(state="normal")
        self.detail.set("Project setup did not complete.")
        messagebox.showerror("Project setup failed", message, parent=self.root)

    def _start_python_install(self) -> None:
        self.busy = True
        self.continue_button.configure(state="disabled")
        self.path_entry.configure(state="disabled")
        self.browse_button.configure(state="disabled")
        self.detail.set("Downloading the official Python installer…")
        self.detail_label.pack(anchor="w", pady=(10, 0))
        self.progress.pack(fill="x", pady=(8, 0))
        self.progress.start(12)
        threading.Thread(target=self._install_worker, daemon=True).start()

    def _install_worker(self) -> None:
        try:
            self.install_dir.mkdir(parents=True, exist_ok=True)
            temp_dir = Path.home() / "AppData" / "Local" / "Temp"
            installer_path = temp_dir / "sagittarius-python-3.14.11-amd64.exe"
            digest = hashlib.sha256()
            with urlopen(PYTHON_INSTALLER_URL, timeout=30) as response, installer_path.open("wb") as output:
                while True:
                    block = response.read(1024 * 256)
                    if not block:
                        break
                    output.write(block)
                    digest.update(block)

            if digest.hexdigest().lower() != PYTHON_INSTALLER_SHA256:
                installer_path.unlink(missing_ok=True)
                raise RuntimeError("The downloaded installer did not match Python.org's published SHA-256 checksum.")

            self.root.after(0, lambda: self.detail.set("Download verified. Running Python setup…"))
            result = subprocess.run(
                [
                    str(installer_path),
                    "/passive",
                    "InstallAllUsers=0",
                    f"TargetDir={self.install_dir}",
                    "Include_pip=1",
                    "Include_launcher=0",
                    "Include_test=0",
                    "PrependPath=0",
                ],
                check=False,
                timeout=900,
            )
            if result.returncode not in (0, 3010):
                raise RuntimeError(f"Python setup exited with code {result.returncode}.")

            python_exe = self.install_dir / "python.exe"
            details = environment.inspect_python(python_exe)
            if not details or tuple(map(int, details[0].split(".")[:2])) != environment.TARGET_MAJOR_MINOR or details[1] != environment.TARGET_BITS:
                raise RuntimeError("Setup finished, but the Python found in the selected folder did not pass the version and architecture check.")

            selected = (python_exe, details[0], details[1])
            self.root.after(0, lambda: self._installation_finished(selected))
        except Exception as exc:
            self.root.after(0, lambda error=str(exc): self._installation_failed(error))

    def _stop_progress(self) -> None:
        self.progress.stop()
        self.progress.pack_forget()
        self.busy = False

    def _installation_finished(self, selected: tuple[Path, str, int]) -> None:
        self._stop_progress()
        self.selected_python = selected
        self.continue_button.configure(state="normal")
        self.path_entry.configure(state="normal")
        self.browse_button.configure(state="normal")
        self.detail.set(f"Python {selected[1]} (64-bit) installed and verified at {selected[0]}")
        messagebox.showinfo(
            "Python installed",
            f"Python {selected[1]} (64-bit) is ready at:\n{selected[0]}\n\nPackage install choice: {self._environment_label()}\n\nSelect Continue to download the app and install its Python packages.",
            parent=self.root,
        )

    def _environment_label(self) -> str:
        return "virtual environment" if self.environment_choice.get() == "venv" else "global Python"

    def _installation_failed(self, message: str) -> None:
        self._stop_progress()
        self.continue_button.configure(state="normal")
        self.path_entry.configure(state="normal")
        self.browse_button.configure(state="normal")
        self.detail.set("Python setup did not complete.")
        messagebox.showerror("Python installation failed", message, parent=self.root)


def main() -> None:
    root = tk.Tk()
    InstallerWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
