import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import re
import threading
import ctypes
import sys

# --- Self-Elevation Check ---
# This forces the standard Windows UAC prompt if not running as Admin
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

if not is_admin():
    # Relaunch the script/exe with admin rights
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()

USBIP_CMD = "usbip.exe"

def run_cmd(args, timeout_secs=None):
    try:
        result = subprocess.run(
            [USBIP_CMD] + args, 
            capture_output=True, 
            text=True, 
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=timeout_secs
        )
        return result.stdout + result.stderr
    except FileNotFoundError:
        messagebox.showerror("Error", f"{USBIP_CMD} not found. Make sure it is in the same folder.")
        return ""
    except subprocess.TimeoutExpired:
        return "TIMEOUT"

def scan_devices():
    ip = ip_entry.get().strip()
    if not ip:
        messagebox.showwarning("Input Needed", "Please enter a Server IP Address.")
        return
    
    remote_list.delete(0, tk.END)
    output = run_cmd(["list", "-r", ip], timeout_secs=5)
    
    if output == "TIMEOUT":
        messagebox.showwarning("Timeout", "Could not reach the server.")
        return

    for line in output.splitlines():
        match = re.search(r'^\s+([a-zA-Z0-9.-]+):\s+(.*)', line)
        if match:
            remote_list.insert(tk.END, f"{match.group(1)} | {match.group(2)}")

def attach_device_thread(ip, busid):
    output = ""
    try:
        # We capture output just like the list and port commands
        result = subprocess.run(
            [USBIP_CMD, "attach", "-r", ip, "-b", busid], 
            capture_output=True, 
            text=True, 
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=2 
        )
        output = result.stdout + result.stderr
        
    except subprocess.TimeoutExpired as e:
        # If the driver holds the pipe and causes a timeout, we grab the text it left behind!
        out_str = e.stdout.decode('utf-8', errors='ignore') if isinstance(e.stdout, bytes) else (e.stdout or "")
        err_str = e.stderr.decode('utf-8', errors='ignore') if isinstance(e.stderr, bytes) else (e.stderr or "")
        output = out_str + err_str
        
    except Exception as e:
        app.after(0, lambda err=e: messagebox.showerror("Error", f"Execution failed: {err}"))
        app.after(0, finish_attach)
        return

    # Now we parse the actual output string, just like you suggested
    if "succesfully attached" in output.lower():
        # It worked! Silently proceed to refresh the UI.
        pass
    else:
        # If it failed, pop up a box showing exactly what usbip.exe complained about
        app.after(0, lambda msg=output: messagebox.showerror("Attach Message", f"Result:\n{msg.strip()}"))

    # Safely tell the GUI thread to wrap things up
    app.after(0, finish_attach)

def finish_attach():
    refresh_ports()
    attach_btn.config(text="Attach Selected", state=tk.NORMAL)

def attach_device():
    selection = remote_list.curselection()
    if not selection:
        return
    
    item = remote_list.get(selection[0])
    busid = item.split(" | ")[0].strip()
    ip = ip_entry.get().strip()
    
    attach_btn.config(text="Attaching...", state=tk.DISABLED)
    threading.Thread(target=attach_device_thread, args=(ip, busid), daemon=True).start()

def refresh_ports():
    local_list.delete(0, tk.END)
    output = run_cmd(["port"], timeout_secs=5)
    
    if output == "TIMEOUT":
        return

    current_port = ""
    for line in output.splitlines():
        port_match = re.search(r'^Port (\d+):', line)
        if port_match:
            current_port = port_match.group(1)
        elif current_port and line.strip():
            desc = line.strip()
            if "Port in Use" not in desc:
                local_list.insert(tk.END, f"Port {current_port} | {desc}")
                current_port = ""

def detach_device():
    selection = local_list.curselection()
    if not selection:
        return
    
    item = local_list.get(selection[0])
    port = item.split(" | ")[0].replace("Port", "").strip()
    
    run_cmd(["detach", "-p", port], timeout_secs=5)
    refresh_ports()

# --- GUI Setup ---
app = tk.Tk()
app.title("USB/IP Manager")
app.geometry("420x460")
app.resizable(False, False)

# Apply Windows native visual styles
style = ttk.Style(app)
if "vista" in style.theme_names():
    style.theme_use("vista")

ttk.Label(app, text="Server IP Address:").pack(pady=(15, 0))
ip_entry = ttk.Entry(app, width=25, justify="center")
ip_entry.pack(pady=5)
ip_entry.focus_set() # Puts the blinking cursor here immediately

ttk.Button(app, text="Scan Remote USBs", command=scan_devices, width=25).pack(pady=5)

ttk.Label(app, text="Available Devices:").pack(pady=(10, 0))
remote_list = tk.Listbox(app, width=60, height=5)
remote_list.pack()

attach_btn = ttk.Button(app, text="Attach Selected", command=attach_device, width=25)
attach_btn.pack(pady=5)

ttk.Label(app, text="Currently Attached Ports:").pack(pady=(10, 0))
local_list = tk.Listbox(app, width=60, height=5)
local_list.pack()

frame = ttk.Frame(app)
frame.pack(pady=10)
ttk.Button(frame, text="Refresh Ports", command=refresh_ports, width=15).grid(row=0, column=0, padx=5)
ttk.Button(frame, text="Detach Selected", command=detach_device, width=15).grid(row=0, column=1, padx=5)

refresh_ports()
app.mainloop()