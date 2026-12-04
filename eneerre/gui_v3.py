"""V3 controls integrated into the V2 Tk interface."""
import tkinter as tk
from tkinter import ttk,filedialog,simpledialog
from pathlib import Path
import os
from .core import read

class V3Controls:
    def install_v3(self,frame,notebook):
        self.notebook=notebook;tab=ttk.Frame(notebook,padding=10);notebook.add(tab,text='Microselección V3');self.microtab=tab
        top=ttk.Frame(tab);top.pack(fill='x')
        for label,command in [('Preparar revisión',self.prepare_v3),('Generar V3',self.generate_v3),('Comparar V3',self.compare_v3),('Exportar revisión',self.export_review_v3),('Importar candidatos',self.import_review_v3),('Modelo local',self.local_review_v3)]:ttk.Button(top,text=label,command=command).pack(side='left',padx=2)
        ttk.Label(tab,text='Conservar / opcional / omitir / revisar. Lo desconocido permanece; 7 s solo dispara una revisión. No hay modelo semántico instalado por defecto.',wraplength=1040).pack(anchor='w',pady=6)
        box=ttk.Frame(tab);box.pack(fill='both',expand=True);self.mtree=ttk.Treeview(box,columns=('id','range','role','decision','information'),show='headings',height=8)
        for key,label,width in [('id','Unidad',160),('range','Segundos originales',150),('role','Función',100),('decision','Decisión',110),('information','Información / duda',500)]:self.mtree.heading(key,text=label);self.mtree.column(key,width=width)
        bar=ttk.Scrollbar(box,orient='vertical',command=self.mtree.yview);self.mtree.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');self.mtree.pack(fill='both',expand=True);self.mtree.bind('<<TreeviewSelect>>',self.micro_selection)
        row=ttk.Frame(tab);row.pack(fill='x',pady=5);self.micro_start=tk.StringVar();self.micro_end=tk.StringVar();self.micro_role=tk.StringVar();self.micro_decision=tk.StringVar()
        from .micro import ROLES
        for label,var in [('IN s',self.micro_start),('OUT s',self.micro_end)]:ttk.Label(row,text=label).pack(side='left');ttk.Entry(row,textvariable=var,width=9).pack(side='left',padx=4)
        ttk.Combobox(row,textvariable=self.micro_role,values=sorted(ROLES),width=15,state='readonly').pack(side='left',padx=5);ttk.Combobox(row,textvariable=self.micro_decision,values=['keep','optional','drop','review'],width=12,state='readonly').pack(side='left')
        ttk.Button(row,text='Guardar corrección',command=self.save_micro).pack(side='left',padx=5);ttk.Button(row,text='Dividir unidad',command=self.split_micro).pack(side='left')
        self.micro_required=tk.BooleanVar();ttk.Checkbutton(tab,text='Esta unidad aporta información imprescindible',variable=self.micro_required).pack(anchor='w')
        self.micro_info=tk.StringVar();self.micro_reason=tk.StringVar();self.micro_requires=tk.StringVar()
        for label,var in [('Información concreta',self.micro_info),('Motivo / incertidumbre',self.micro_reason),('Depende de IDs (coma)',self.micro_requires)]:
            row=ttk.Frame(tab);row.pack(fill='x',pady=2);ttk.Label(row,text=label,width=24).pack(side='left');ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True)
        self.micro_details=tk.Text(tab,height=5,wrap='word');self.micro_details.pack(fill='x',pady=5)
    def refresh_micro(self):
        self.mtree.delete(*self.mtree.get_children());self.micro_by_id={}
        if not self.project or not (self.project/'v3/micro.json').exists():return
        cat=read(self.project/'v3/micro.json')
        for u in sorted(cat['units'],key=lambda u:(u['start'],u['id'])):
            self.micro_by_id[u['id']]=u;self.mtree.insert('','end',iid=u['id'],values=(u['id'],f"{u['start']:.2f}–{u['end']:.2f}",u['role'],u['decision']+' / '+u['status'],u['information']))
    def micro_selection(self,event=None):
        if not self.mtree.selection():return
        u=self.micro_by_id[self.mtree.selection()[0]]
        for var,key in [(self.micro_start,'start'),(self.micro_end,'end'),(self.micro_role,'role'),(self.micro_decision,'decision'),(self.micro_info,'information'),(self.micro_reason,'reason')]:var.set(str(u[key]))
        cat=read(self.project/'v3/micro.json');self.micro_required.set(any(e['essential'] and u['id'] in e['required_units'] for e in cat['events']))
        self.micro_requires.set(', '.join(u['requires']));self.micro_details.delete('1.0','end');self.micro_details.insert('end','Evidencia: '+', '.join(u['evidence_ids'])+'\nVoz: '+str(u.get('attribution',{'speaker':'unknown'}))+'\nOrigen: '+u.get('provenance','unknown')+'\nGuardar una decisión revisada no reentrena un modelo. Generar V3 aplica el cambio y comprueba dependencias.')
    def prepare_v3(self):
        if self.busy or not self.project:return
        try:
            from .v3_review import prepare_catalog
            prepare_catalog(self.project);self.refresh_micro();self.notebook.select(self.microtab);self.status.set('Evidencia preparada. Los candidatos nuevos requieren interpretación; no se los presenta como chistes o historia confirmada.')
        except Exception as e:self.error(e)
    def generate_v3(self):
        if self.busy or not self.project:return
        try:
            from .v3_review import prepare_catalog
            from .v3 import generate
            prepare_catalog(self.project);project=self.project;target=float(self.target.get());self.worker(lambda:generate(project,target))
        except Exception as e:self.error(e)
    def compare_v3(self):
        if self.project and (self.project/'COMPARACION_V2_V3.md').exists():os.startfile(self.project/'COMPARACION_V2_V3.md')
        else:self.error('Generá primero la propuesta V3.')
    def save_micro(self):
        if self.busy or not self.mtree.selection():return
        try:
            from .v3_review import save_correction
            uid=self.mtree.selection()[0];start=float(self.micro_start.get());end=float(self.micro_end.get());e=read(self.project/'v3/evidence.json');refs=[x['id'] for x in e['items'] if x['start']<end and x['end']>start and x['modality'] in ('transcript','image')]
            save_correction(self.project,uid,dict(required_information=self.micro_required.get(),start=start,end=end,role=self.micro_role.get(),decision=self.micro_decision.get(),information=self.micro_info.get(),reason=self.micro_reason.get(),requires=[i.strip() for i in self.micro_requires.get().split(',') if i.strip()],evidence_ids=refs))
            self.refresh_micro();self.mtree.selection_set(uid);self.micro_selection();self.status.set('Corrección guardada. Generá V3 para actualizar el plan; las versiones anteriores se conservan.')
        except Exception as e:self.error(e)
    def split_micro(self):
        if self.busy or not self.mtree.selection():return
        try:
            from .v3_review import split_unit
            uid=self.mtree.selection()[0];u=self.micro_by_id[uid];point=simpledialog.askfloat('Dividir unidad','Segundo original donde separar información y relleno:',initialvalue=(u['start']+u['end'])/2,parent=self.root)
            if point is None:return
            split_unit(self.project,uid,point);self.refresh_micro();self.status.set('Ambas partes quedan para revisión. Las dependencias se conservan hasta que las corrijas explícitamente.')
        except Exception as e:self.error(e)
    def export_review_v3(self):
        if self.busy or not self.mtree.selection():return
        u=self.micro_by_id[self.mtree.selection()[0]];project=self.project;planpath=self.plan_path
        from .v3_review import export_packet
        def job():
            path=export_packet(project,u['start'],u['end']);print('Paquete local para revisión: '+str(path),flush=True);return planpath
        self.worker(job)
    def import_review_v3(self):
        if self.busy or not self.project:return
        path=filedialog.askopenfilename(initialdir=self.project/'v3',filetypes=[('Respuesta/candidatos JSON','*.json')])
        if not path:return
        try:
            from .v3_review import import_packet,adopt_candidates
            data=read(path);candidate=import_packet(self.project,path) if data.get('packet_id') else Path(path);adopt_candidates(self.project,candidate);self.refresh_micro();self.status.set('Candidatos importados para revisión. Ninguna decisión externa se aprueba automáticamente.')
        except Exception as e:self.error(e)
    def local_review_v3(self):
        if self.busy or not self.mtree.selection():return
        from .v3_review import local_candidates
        u=self.micro_by_id[self.mtree.selection()[0]];project=self.project;planpath=self.plan_path
        def job():
            path=local_candidates(project,u['start'],u['end']);print('Candidatos locales: '+str(path));return planpath
        self.worker(job)
    def refresh_v3_events(self):
        from .micro import audit_micro
        from .v2 import tc
        if not (self.project/'v3/micro.json').exists():return
        cat=read(self.project/'v3/micro.json');states={e['id']:e for e in audit_micro(self.plan,cat)['events']}
        for e in cat['events']:
            us=[u for u in cat['units'] if u['event_id']==e['id']];deps=sorted({d for u in us for d in u['requires']});description='\n'.join(u['id']+': '+u['information'] for u in us)
            display=dict(e,start=min([u['start'] for u in us] or [0]),kind='información',confidence=min([u['confidence'] for u in us] or [0]),dependencies=deps,description=description,review_status='microselección V3',attribution='Ver unidades',evidence_ids=sorted({r for u in us for r in u['evidence_ids']}),uncertainties=cat.get('limitations',[]))
            self.events_by_id[e['id']]=display;complete=bool(e['required_units']) and states[e['id']]['complete'];self.etree.insert('','end',iid=e['id'],values=(e['title'],tc(display['start']),'V3','Completo' if complete else 'Omitido/parcial',display['confidence'],', '.join(deps)))
