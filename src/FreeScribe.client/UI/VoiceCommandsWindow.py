"""
VoiceCommandsWindow.py

The list of things that can be said while dictating (services/voice_commands.py),
and the choice of who punctuates.

This software is released under the AGPL-3.0 license.
"""

import tkinter as tk
from tkinter import ttk

SECTIONS = (
    ("Punctuation", (("period  /  full stop", "."), ("comma", ","), ("question mark", "?"),
                     ("exclamation mark", "!"), ("colon  /  semicolon", ":  ;"), ("ellipsis", "..."))),
    ("Sentences and layout", (("new sentence", "ends this one, capital next"), ("new line", "next line"),
                              ("new paragraph", "blank line, then continue"), ("tab key", "tab"),
                              ("bullet point", "a line starting with -"),
                              ("numbered list, next number", "1.  2.  3."), ("end list", "leave the list"))),
    ("Capitals", (("cap (word)", "Word"), ("all caps (word)", "WORD"), ("no caps (word)", "word"),
                  ("caps on  /  caps off", "capital on every word"), ("all caps on  /  all caps off", "CAPITALS"),
                  ("cap that  /  all caps that", "changes what you just said"))),
    ("Symbols", (("open paren  /  close paren", "( )"), ("open bracket  /  close bracket", "[ ]"),
                 ("open quote  /  close quote", '"  "'), ("hyphen  /  slash", "joins words: - /"),
                 ("dash", " - "), ("percent sign, degree sign", "%  °"),
                 ("plus sign, equals sign, ampersand", "+  =  &"), ("no space", "joins the next word"))),
    ("Corrections (pause before and after)", (("scratch that", "removes what you just said"),
                                              ("delete last word", "removes one word"),
                                              ("delete last sentence", "removes one sentence"),
                                              ("stop dictation", "stops listening"))),
    ("To type a command as a word", (("literal period", "types the word \"period\""),)),
)


class VoiceCommandsWindow:
    @staticmethod
    def show(root, ui_state):
        window = tk.Toplevel(root)
        window.title("Voice commands")
        window.transient(root)
        outer = ttk.Frame(window, padding=16)
        outer.pack(fill="both", expand=True)
        only = tk.BooleanVar(window, value=bool(ui_state.get("dictation_spoken_only", False)))
        ttk.Checkbutton(outer, text="Type only the punctuation I say", variable=only,
                        command=lambda: ui_state.set("dictation_spoken_only", bool(only.get()))
                        ).pack(anchor="w")
        ttk.Label(outer, text="Off: punctuation is added for you, and what you say replaces it. "
                              "Applies from the next time you start dictating.",
                  wraplength=520, justify="left").pack(anchor="w", pady=(0, 10))
        holder = ttk.Frame(outer)
        holder.pack(fill="both", expand=True)
        table = ttk.Treeview(holder, columns=("say", "get"), show="headings", height=20, selectmode="none")
        table.heading("say", text="Say", anchor="w")
        table.heading("get", text="You get", anchor="w")
        table.column("say", width=300)
        table.column("get", width=260)
        table.tag_configure("section", font=("TkDefaultFont", 0, "bold"))
        for title, rows in SECTIONS:
            table.insert("", "end", values=(title, ""), tags=("section",))
            for say, get in rows:
                table.insert("", "end", values=("    " + say, get))
        scroll = ttk.Scrollbar(holder, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        ttk.Button(outer, text="Close", command=window.destroy).pack(anchor="e", pady=(10, 0))
        window.bind("<Escape>", lambda _e: window.destroy())
        return window
