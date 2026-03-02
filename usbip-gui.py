import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import re
import threading
import ctypes
import sys
import tempfile
import os
import json
import sv_ttk

# --- Configuration & Versioning ---
APP_VERSION = "1.0.0"
USBIP_ENGINE_VER = "usbip-win 0.3.6-dev"

# --- Path Resolution ---
if getattr(sys, 'frozen', False):
    base_dir = os.path.dirname(sys.executable)
else:
    base_dir = os.path.abspath(os.path.dirname(__file__))

USBIP_CMD = os.path.join(base_dir, "usbip.exe")
HISTORY_FILE = os.path.join(base_dir, "usbip_history.json")

# --- UI Functions ---
def show_about(event=None):
    about_text = f"USB/IP Manager\n" \
                 f"Version: {APP_VERSION}\n" \
                 f"Engine: {USBIP_ENGINE_VER}\n\n" \
                 f"Developed by Seiko Santana"
    messagebox.showinfo("About", about_text)

# --- Driver Installation Logic ---
def install_driver():
    msg = "This will attempt to install the USB/IP Virtual Host Controller driver.\n\n" \
          "This requires Administrator rights and may require a system reboot. Proceed?"
    if not messagebox.askyesno("Install Driver", msg):
        return

    install_btn.config(state=tk.DISABLED, text="Installing...")
    
    def _install():
        output = run_cmd(["install"], timeout_secs=15)
        if "successfully" in output.lower() or "installed" in output.lower():
            app.after(0, lambda: messagebox.showinfo("Success", "Driver installed successfully!"))
            app.after(0, lambda: install_btn.config(text="Driver Active", state=tk.DISABLED))
        else:
            app.after(0, lambda: messagebox.showerror("Installation Error", f"Details:\n{output}"))
            app.after(0, lambda: install_btn.config(text="Install Driver", state=tk.NORMAL))
            
    threading.Thread(target=_install, daemon=True).start()

def check_driver_status():
    output = run_cmd(["version"])
    if "version" in output.lower():
        install_btn.config(text="Driver Active", state=tk.DISABLED)

# --- History Management ---
def load_ip_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_ip_history(ip):
    history = load_ip_history()
    if ip in history: history.remove(ip)
    history.insert(0, ip)
    history = history[:10]
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f)
    except:
        pass
    return history

# --- Bulletproof Command Runner ---
def run_cmd(args, timeout_secs=3):
    if not os.path.exists(USBIP_CMD):
        return f"ERROR: usbip.exe not found at:\n{USBIP_CMD}"
    try:
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as temp_out:
            process = subprocess.Popen(
                [USBIP_CMD] + args,
                stdout=temp_out, stderr=temp_out,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            try:
                process.wait(timeout=timeout_secs)
            except subprocess.TimeoutExpired:
                process.kill() 
            temp_out.seek(0)
            return temp_out.read()
    except Exception as e:
        return f"ERROR: {e}"

# --- Logic Functions ---
def scan_devices():
    ip = ip_entry.get().strip()
    if not ip:
        messagebox.showwarning("Input Needed", "Please enter a Server IP Address.")
        return
    new_history = save_ip_history(ip)
    ip_entry['values'] = new_history
    remote_list.delete(0, tk.END)
    scan_btn.config(state=tk.DISABLED, text="Scanning...")
    def _scan():
        output = run_cmd(["list", "-r", ip], timeout_secs=5)
        app.after(0, lambda: scan_btn.config(state=tk.NORMAL, text="Scan Devices"))
        if "ERROR:" in output:
            app.after(0, lambda: messagebox.showerror("Scan Error", output))
            return
        found = False
        for line in output.splitlines():
            match = re.search(r'^\s+([a-zA-Z0-9.-]+):\s+(.*)', line)
            if match:
                found = True
                app.after(0, lambda m=match: remote_list.insert(tk.END, f"{m.group(1)} | {m.group(2)}"))
        if not found and output.strip():
            app.after(0, lambda: messagebox.showinfo("Scan Result", "No devices found or connection refused."))
    threading.Thread(target=_scan, daemon=True).start()

def attach_device_thread(ip, busid):
    output = run_cmd(["attach", "-r", ip, "-b", busid], timeout_secs=3)
    app.after(0, lambda: finish_attach(output))

def finish_attach(output):
    if "succesfully attached" in output.lower(): pass 
    elif "ERROR:" in output: messagebox.showerror("Execution Error", output)
    elif output.strip(): messagebox.showinfo("Attach Result", output.strip())
    refresh_ports()
    attach_btn.config(text="Attach Selected", state=tk.NORMAL)

def attach_device():
    selection = remote_list.curselection()
    if not selection: return
    item = remote_list.get(selection[0])
    busid = item.split(" | ")[0].strip()
    ip = ip_entry.get().strip()
    save_ip_history(ip)
    attach_btn.config(text="Attaching...", state=tk.DISABLED)
    threading.Thread(target=attach_device_thread, args=(ip, busid), daemon=True).start()

def refresh_ports():
    local_list.delete(0, tk.END)
    refresh_btn.config(state=tk.DISABLED)
    def _refresh():
        output = run_cmd(["port"], timeout_secs=3)
        current_port = ""
        for line in output.splitlines():
            port_match = re.search(r'^Port (\d+):', line)
            if port_match:
                current_port = port_match.group(1)
            elif current_port and line.strip():
                desc = line.strip()
                if "Port in Use" not in desc:
                    app.after(0, lambda p=current_port, d=desc: local_list.insert(tk.END, f"Port {p} | {d}"))
                    current_port = ""
        app.after(0, lambda: refresh_btn.config(state=tk.NORMAL))
    threading.Thread(target=_refresh, daemon=True).start()

def detach_device():
    selection = local_list.curselection()
    if not selection: return
    item = local_list.get(selection[0])
    port = item.split(" | ")[0].replace("Port", "").strip()
    run_cmd(["detach", "-p", port], timeout_secs=3)
    refresh_ports()

# --- GUI Setup ---
app = tk.Tk()
app.title("USB/IP Manager")
app.geometry("700x530")
app.resizable(False, False)

sv_ttk.set_theme("dark") 

main_frame = ttk.Frame(app, padding=(20, 20, 20, 10))
main_frame.pack(fill=tk.BOTH, expand=True)

# 1. Connection Frame
conn_frame = ttk.LabelFrame(main_frame, text="System & Connection", padding=15)
conn_frame.pack(fill=tk.X, pady=(0, 20))

row1 = ttk.Frame(conn_frame)
row1.pack(fill=tk.X, pady=(0, 10))
ttk.Label(row1, text="IP Address:", font=("Segoe UI Variable", 10)).pack(side=tk.LEFT, padx=(0, 10))
saved_ips = load_ip_history()
ip_entry = ttk.Combobox(row1, width=28, values=saved_ips)
if saved_ips: ip_entry.set(saved_ips[0])
else: ip_entry.set("192.168.1.1")
ip_entry.pack(side=tk.LEFT, padx=(0, 20))
ip_entry.focus_set()
scan_btn = ttk.Button(row1, text="Scan Devices", command=scan_devices, width=20)
scan_btn.pack(side=tk.LEFT)

row2 = ttk.Frame(conn_frame)
row2.pack(fill=tk.X)
install_btn = ttk.Button(row2, text="Install Driver", command=install_driver, width=20)
install_btn.pack(side=tk.RIGHT)
ttk.Label(row2, text="First-time setup:", font=("Segoe UI Variable", 9, "italic")).pack(side=tk.RIGHT, padx=10)

# 2. Main Content
content_frame = ttk.Frame(main_frame)
content_frame.pack(fill=tk.BOTH, expand=True)
content_frame.columnconfigure(0, weight=1); content_frame.columnconfigure(1, weight=1)

remote_frame = ttk.LabelFrame(content_frame, text="Available Remote Devices", padding=15)
remote_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
attach_btn = ttk.Button(remote_frame, text="Attach Selected", command=attach_device, style="Accent.TButton")
attach_btn.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))
rf = ttk.Frame(remote_frame); rf.pack(fill=tk.BOTH, expand=True)
rs = ttk.Scrollbar(rf); rs.pack(side=tk.RIGHT, fill=tk.Y)
remote_list = tk.Listbox(rf, yscrollcommand=rs.set, font=("Segoe UI", 9), bd=0, highlightthickness=0, bg="#202020", fg="#ffffff")
remote_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True); rs.config(command=remote_list.yview)

local_frame = ttk.LabelFrame(content_frame, text="Currently Attached Ports", padding=15)
local_frame.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
bf = ttk.Frame(local_frame); bf.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))
bf.columnconfigure(0, weight=1); bf.columnconfigure(1, weight=1)
refresh_btn = ttk.Button(bf, text="Refresh", command=refresh_ports); refresh_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5))
ttk.Button(bf, text="Detach", command=detach_device).grid(row=0, column=1, sticky="ew", padx=(5, 0))
lf = ttk.Frame(local_frame); lf.pack(fill=tk.BOTH, expand=True)
ls = ttk.Scrollbar(lf); ls.pack(side=tk.RIGHT, fill=tk.Y)
local_list = tk.Listbox(lf, yscrollcommand=ls.set, font=("Segoe UI", 9), bd=0, highlightthickness=0, bg="#202020", fg="#ffffff")
local_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True); ls.config(command=local_list.yview)

# 3. Watermark (Clickable)
watermark = ttk.Label(main_frame, text="Seiko Santana", font=("Segoe UI Variable", 8), foreground="#555555", cursor="hand2")
watermark.pack(side=tk.BOTTOM, anchor=tk.SE, pady=(10, 0))
watermark.bind("<Button-1>", show_about)

check_driver_status()
refresh_ports()
app.mainloop()