"""Edit the companion's two banks while the preview is closed."""
from tkinter import Tk, StringVar, ttk, messagebox
from element_dual_kb import CONTROLS, DEFAULTS, ROOT, KbPair, load_banks
from element_settings import save_json


def configure():
    root = Tk()
    root.title("Nudge   /   Second Kb   ·   Preview")
    root.resizable(False, False)
    path = ROOT / "Kb2.json"
    try:
        banks = load_banks(path)
    except ValueError:
        banks = DEFAULTS
        messagebox.showwarning("Kb 2", "The assignment file is invalid. Save to restore the defaults.")
    card = ttk.Frame(root, padding=18)
    card.pack(fill="both", expand=True)
    ttk.Label(card, text="Second Kb", font=("Segoe UI", 16, "bold")).pack(anchor="w")
    ttk.Label(card, text="Resolve Color     /     Hold A for fine control, tap B to switch banks").pack(anchor="w", pady=(3,14))
    tabs = ttk.Notebook(card)
    tabs.pack(fill="x")
    entries = {}
    choices = tuple(CONTROLS) + ("Disabled",)
    for name in ("A","B"):
        frame = ttk.Frame(tabs, padding=10)
        tabs.add(frame, text=f"    Bank {name}    ")
        entries[name] = []
        for i, action in enumerate(banks[name]):
            var = StringVar(value=action or "Disabled")
            entries[name].append(var)
            cell = ttk.Frame(frame, padding=5)
            cell.grid(row=i//3, column=i%3, sticky="w")
            ttk.Label(cell, text=f"Knob {i+1}").pack(anchor="w")
            ttk.Combobox(cell, values=choices, state="readonly", width=16, textvariable=var).pack(pady=(2,4))

    def restore():
        for name, row in entries.items():
            for i, var in enumerate(row):
                var.set(DEFAULTS[name][i])

    def swap():
        try:
            pair = KbPair(ROOT / "kb-pair.json")
            if len(pair.slots) != 2:
                messagebox.showinfo("Kb 2", "Connect both panels and run the preview once before swapping.")
                return
            save_json(pair.path, pair.slots[::-1])
            messagebox.showinfo("Kb 2", "Panel roles swapped. Reopen the preview to use them.")
        except (OSError,ValueError) as exc:
            messagebox.showerror("Kb 2", str(exc))

    def save():
        try:
            save_json(path, {key:[v.get() if v.get() in CONTROLS else "" for v in row]
                             for key,row in entries.items()})
        except OSError as exc:
            messagebox.showerror("Kb 2", str(exc))
            return
        root.destroy()

    actions = ttk.Frame(card)
    actions.pack(fill="x",pady=(14,0))
    ttk.Button(actions,text="Swap panel roles",command=swap).pack(side="left")
    ttk.Button(actions,text="Defaults",command=restore).pack(side="left",padx=6)
    ttk.Button(actions,text="Save banks",command=save).pack(side="right")
    ttk.Label(card,text="Reopen the preview for changes to take effect.").pack(anchor="w",pady=(12,0))
    root.mainloop()


if __name__ == "__main__":
    configure()

