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

# --- Self-Elevation Check ---
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

if not is_admin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()

USBIP_CMD = "usbip.exe"
HISTORY_FILE = "usbip_history.json"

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
    if ip in history:
        history.remove(ip)  # Remove it if it exists so we can bump it to the top
    history.insert(0, ip)   # Put the newest IP at index 0
    history = history[:10]  # Keep only the last 10 entries to keep it clean
    
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f)
    except Exception as e:
        print(f"Could not save history: {e}")
        
    return history

# --- Bulletproof Command Runner ---
def run_cmd(args, timeout_secs=3):
    if not os.path.exists(USBIP_CMD):
        return f"ERROR: {USBIP_CMD} not found in this directory."
        
    try:
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as temp_out:
            process = subprocess.Popen(
                [USBIP_CMD] + args,
                stdout=temp_out,
                stderr=temp_out,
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
    
    # Save to history and update the dropdown list natively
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
    if "succesfully attached" in output.lower():
        pass 
    elif "ERROR:" in output:
        messagebox.showerror("Execution Error", output)
    elif output.strip():
        messagebox.showinfo("Attach Result", output.strip())
        
    refresh_ports()
    attach_btn.config(text="Attach Selected", state=tk.NORMAL)

def attach_device():
    selection = remote_list.curselection()
    if not selection:
        return
    
    item = remote_list.get(selection[0])
    busid = item.split(" | ")[0].strip()
    ip = ip_entry.get().strip()
    
    # Also save to history on attach, just in case they skipped scanning
    new_history = save_ip_history(ip)
    ip_entry['values'] = new_history
    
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
    if not selection:
        return
    
    item = local_list.get(selection[0])
    port = item.split(" | ")[0].replace("Port", "").strip()
    
    run_cmd(["detach", "-p", port], timeout_secs=3)
    refresh_ports()

# --- GUI Setup ---
app = tk.Tk()
app.title("USB/IP Manager")
app.geometry("700x450")
app.resizable(False, False)

sv_ttk.set_theme("dark") 

# Main Container
main_frame = ttk.Frame(app, padding=20)
main_frame.pack(fill=tk.BOTH, expand=True)

# 1. Top Bar: Connection Details
conn_frame = ttk.LabelFrame(main_frame, text="Server Connection", padding=15)
conn_frame.pack(fill=tk.X, pady=(0, 20))

ttk.Label(conn_frame, text="IP Address:", font=("Segoe UI Variable", 10)).pack(side=tk.LEFT, padx=(0, 10))

# --- The New Combobox ---
saved_ips = load_ip_history()
ip_entry = ttk.Combobox(conn_frame, width=28, values=saved_ips)
if saved_ips:
    ip_entry.set(saved_ips[0]) # Auto-fill the most recent IP
else:
    ip_entry.set("192.168.1.1") # Fallback if history is empty
ip_entry.pack(side=tk.LEFT, padx=(0, 20))
ip_entry.focus_set()

scan_btn = ttk.Button(conn_frame, text="Scan Devices", command=scan_devices, width=20)
scan_btn.pack(side=tk.LEFT)

# 2. Main Content
content_frame = ttk.Frame(main_frame)
content_frame.pack(fill=tk.BOTH, expand=True)
content_frame.columnconfigure(0, weight=1)
content_frame.columnconfigure(1, weight=1)

# Left Column: Remote Devices
remote_frame = ttk.LabelFrame(content_frame, text="Available Remote Devices", padding=15)
remote_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

attach_btn = ttk.Button(remote_frame, text="Attach Selected", command=attach_device, style="Accent.TButton")
attach_btn.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))

remote_list_frame = ttk.Frame(remote_frame)
remote_list_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

remote_scroll = ttk.Scrollbar(remote_list_frame)
remote_scroll.pack(side=tk.RIGHT, fill=tk.Y)
remote_list = tk.Listbox(remote_list_frame, yscrollcommand=remote_scroll.set, font=("Segoe UI", 9), 
                         activestyle="none", highlightthickness=0, bd=0, bg="#202020", fg="#ffffff")
remote_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
remote_scroll.config(command=remote_list.yview)

# Right Column: Local Ports
local_frame = ttk.LabelFrame(content_frame, text="Currently Attached Ports", padding=15)
local_frame.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

btn_frame = ttk.Frame(local_frame)
btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))
btn_frame.columnconfigure(0, weight=1)
btn_frame.columnconfigure(1, weight=1)

refresh_btn = ttk.Button(btn_frame, text="Refresh", command=refresh_ports)
refresh_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5))
ttk.Button(btn_frame, text="Detach", command=detach_device).grid(row=0, column=1, sticky="ew", padx=(5, 0))

local_list_frame = ttk.Frame(local_frame)
local_list_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

local_scroll = ttk.Scrollbar(local_list_frame)
local_scroll.pack(side=tk.RIGHT, fill=tk.Y)
local_list = tk.Listbox(local_list_frame, yscrollcommand=local_scroll.set, font=("Segoe UI", 9), 
                        activestyle="none", highlightthickness=0, bd=0, bg="#202020", fg="#ffffff")
local_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
local_scroll.config(command=local_list.yview)

refresh_ports()
app.mainloop()