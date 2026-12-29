"""A small native local GUI. Blender runs out of process on a worker thread."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading, queue, json
from .core import inspect,optimize

class Window:
    def __init__(self,root):
        self.root=root;root.title('MeshBudgeteer | Local game asset optimizer');root.geometry('780x620');root.minsize(630,470)
        self.source=tk.StringVar();self.output=tk.StringVar();self.blender=tk.StringVar();self.ratio=tk.DoubleVar(value=.6);self.size=tk.StringVar(value='1024');self.status=tk.StringVar(value='Choose a local static 3D asset.');self.q=queue.Queue()
        style=ttk.Style();style.theme_use('clam');style.configure('TFrame',background='#17202c');style.configure('TLabel',background='#17202c',foreground='#edf2f7');style.configure('Title.TLabel',font=('Arial',21,'bold'));style.configure('TButton',padding=8);style.configure('TEntry',padding=6)
        outer=ttk.Frame(root,padding=20);outer.pack(fill='both',expand=True);outer.columnconfigure(1,weight=1);outer.rowconfigure(8,weight=1)
        ttk.Label(outer,text='MeshBudgeteer',style='Title.TLabel').grid(row=0,column=0,columnspan=3,sticky='w');ttk.Label(outer,text='Offline • original untouched • real Blender optimization').grid(row=1,column=0,columnspan=3,sticky='w',pady=(0,12))
        for row,label,var,callback in [(2,'Input file',self.source,self.pick_source),(3,'Output GLB',self.output,self.pick_output),(4,'Blender (optional)',self.blender,self.pick_blender)]:
            ttk.Label(outer,text=label).grid(row=row,column=0,sticky='w',pady=4);ttk.Entry(outer,textvariable=var).grid(row=row,column=1,sticky='ew',padx=8);ttk.Button(outer,text='Browse…',command=callback).grid(row=row,column=2)
        ttk.Label(outer,text='Mesh ratio (0.05–1)').grid(row=5,column=0,sticky='w');ttk.Entry(outer,textvariable=self.ratio).grid(row=5,column=1,sticky='w',padx=8,pady=5)
        ttk.Label(outer,text='Max texture pixels').grid(row=6,column=0,sticky='w');ttk.Combobox(outer,textvariable=self.size,values=('64','128','256','512','1024','2048','4096','8192'),width=12).grid(row=6,column=1,sticky='w',padx=8)
        buttons=ttk.Frame(outer);buttons.grid(row=7,column=0,columnspan=3,sticky='ew',pady=12);self.inspect_btn=ttk.Button(buttons,text='Analyze asset',command=lambda:self.start(False));self.inspect_btn.pack(side='left');self.opt_btn=ttk.Button(buttons,text='Optimize to new GLB',command=lambda:self.start(True));self.opt_btn.pack(side='left',padx=8)
        self.result=tk.Text(outer,background='#0d1520',foreground='#ccdfeb',insertbackground='white',font=('Consolas',11),wrap='none',height=10);self.result.grid(row=8,column=0,columnspan=3,sticky='nsew');ttk.Label(outer,textvariable=self.status).grid(row=9,column=0,columnspan=3,sticky='w',pady=10);self.poll()
    def pick_source(self):
        f=filedialog.askopenfilename(filetypes=[('3D assets','*.glb *.gltf *.blend')]);
        if f:
            self.source.set(f);p=Path(f);self.output.set(str(p.with_name(p.stem+'-optimized.glb')))
    def pick_output(self):
        f=filedialog.asksaveasfilename(defaultextension='.glb',filetypes=[('GLB','*.glb')]);
        if f:self.output.set(f)
    def pick_blender(self):
        f=filedialog.askopenfilename();
        if f:self.blender.set(f)
    def start(self,do_opt):
        try: args=(self.source.get(),self.output.get(),float(self.ratio.get()),int(self.size.get()),self.blender.get() or None)
        except Exception as e: messagebox.showerror('Invalid settings',str(e));return
        self.inspect_btn.state(['disabled']);self.opt_btn.state(['disabled']);self.status.set('Running Blender… please wait')
        def work():
            s,out,ratio,size,bl=args
            try:self.q.put((True,optimize(s,out,mesh_ratio=ratio,texture_size=size,blender=bl) if do_opt else inspect(s,blender=bl)))
            except Exception as e:self.q.put((False,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            ok,value=self.q.get_nowait();self.result.delete('1.0','end');self.result.insert('end',json.dumps(value,indent=2,ensure_ascii=False) if ok else value);self.status.set('Complete.' if ok else 'Stopped safely — see details.');self.inspect_btn.state(['!disabled']);self.opt_btn.state(['!disabled'])
        except queue.Empty:pass
        self.root.after(125,self.poll)

def launch():
    root=tk.Tk();Window(root);root.mainloop()
