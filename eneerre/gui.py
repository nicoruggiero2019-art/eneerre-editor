import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,os,traceback,contextlib,subprocess
from .core import *
from .pipeline import process,PROFILES,review

from .gui_v3 import V3Controls

class App(V3Controls):
    def __init__(self,root):
        self.root=root; self.project=None;self.plan=None;self.plan_path=None;self.busy=False;self.messages=queue.Queue()
        root.title('EDITOR ENEERRE · Rough cuts gaming · V3');root.geometry('1160x820');root.minsize(940,680)
        style=ttk.Style();style.theme_use('clam');style.configure('TFrame',background='#151a22');style.configure('TLabel',background='#151a22',foreground='#e3e9f2');style.configure('Title.TLabel',font=('Segoe UI',20,'bold'));style.configure('TButton',padding=7);style.configure('Treeview',rowheight=27)
        root.configure(bg='#151a22');frame=ttk.Frame(root,padding=20);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='EDITOR ENEERRE',style='Title.TLabel').pack(anchor='w');ttk.Label(frame,text='Montaje narrativo local · Propuestas WIP · Revisión humana de continuidad').pack(anchor='w',pady=(0,15))
        line=ttk.Frame(frame);line.pack(fill='x');self.source=tk.StringVar();ttk.Entry(line,textvariable=self.source).pack(side='left',fill='x',expand=True);ttk.Button(line,text='Elegir grabación',command=self.choose).pack(side='left',padx=8)
        line=ttk.Frame(frame);line.pack(fill='x',pady=10);self.profile=tk.StringVar(value='TERROR');ttk.Label(line,text='Perfil').pack(side='left');ttk.Combobox(line,textvariable=self.profile,values=list(PROFILES),state='readonly',width=16).pack(side='left',padx=8)
        self.target=tk.StringVar(value='12');ttk.Label(line,text='Minutos orientativos').pack(side='left');ttk.Entry(line,textvariable=self.target,width=5).pack(side='left',padx=8)
        self.normalize=tk.BooleanVar(value=True);ttk.Checkbutton(line,text='Crear medio alineado/CFR si hace falta',variable=self.normalize).pack(side='left',padx=8)
        line=ttk.Frame(frame);line.pack(fill='x');ttk.Button(line,text='Analizar / reanudar',command=self.analyze).pack(side='left');ttk.Button(line,text='Abrir proyecto guardado',command=self.open_project).pack(side='left',padx=8);ttk.Button(line,text='Abrir carpeta',command=self.folder).pack(side='left');ttk.Button(line,text='Exportar XML',command=self.export).pack(side='right')
        v2line=ttk.Frame(frame);v2line.pack(fill='x',pady=(8,0));ttk.Button(v2line,text='Planificar V2 desde acontecimientos',command=self.generate_v2).pack(side='left');ttk.Button(v2line,text='Abrir registro de acontecimientos',command=self.open_events).pack(side='left',padx=8);ttk.Button(v2line,text='Comparación V1 / V2',command=self.open_comparison).pack(side='left')
        self.status=tk.StringVar(value='Elegí una grabación o abrí un plan guardado.');ttk.Label(frame,textvariable=self.status,wraplength=1080).pack(anchor='w',pady=10)
        notebook=ttk.Notebook(frame);notebook.pack(fill='both',expand=True)
        cuts=ttk.Frame(notebook,padding=10);notebook.add(cuts,text='Plan de cortes');joins=ttk.Frame(notebook,padding=10);notebook.add(joins,text='Empalmes dudosos');logframe=ttk.Frame(notebook,padding=10);notebook.add(logframe,text='Progreso y errores')
        eventtab=ttk.Frame(notebook,padding=10);notebook.add(eventtab,text='Acontecimientos V2');self.etree=ttk.Treeview(eventtab,columns=('id','time','kind','state','confidence','dependencies'),show='headings')
        for key,label,width in [('id','Acontecimiento',200),('time','Origen',100),('kind','Tipo',80),('state','Conservación',130),('confidence','Confianza',80),('dependencies','Contexto necesario',420)]:self.etree.heading(key,text=label);self.etree.column(key,width=width)
        self.etree.pack(fill='both',expand=True);self.etree.bind('<<TreeviewSelect>>',self.event_selection);self.eventdetail=tk.Text(eventtab,height=9,wrap='word');self.eventdetail.pack(fill='x',pady=10)
        eventbuttons=ttk.Frame(eventtab);eventbuttons.pack(fill='x');ttk.Button(eventbuttons,text='Confirmar interpretación',command=lambda:self.set_event_status('human_confirmed')).pack(side='left');ttk.Button(eventbuttons,text='Excluir acontecimiento',command=lambda:self.set_event_status('rejected')).pack(side='left',padx=8);ttk.Label(eventbuttons,text='Después, Planificar V2 aplica los cambios.').pack(side='left')
        self.tree=ttk.Treeview(cuts,columns=('n','in','out','duration','confidence','reason'),show='headings',height=10)
        for key,label,width in [('n','#',40),('in','IN · fotograma',120),('out','OUT · exclusivo',120),('duration','Duración',90),('confidence','Confianza',80),('reason','Motivo',490)]: self.tree.heading(key,text=label);self.tree.column(key,width=width,stretch=key=='reason')
        self.tree.pack(fill='both',expand=True);self.tree.bind('<<TreeviewSelect>>',self.selection)
        self.detail=tk.StringVar(value='Los IN/OUT usan los FPS racionales de la fuente. OUT es exclusivo.');ttk.Label(cuts,textvariable=self.detail,wraplength=1020).pack(anchor='w',pady=8)
        line=ttk.Frame(cuts);line.pack(fill='x');self.inframe=tk.StringVar();self.outframe=tk.StringVar();ttk.Label(line,text='IN').pack(side='left');ttk.Entry(line,textvariable=self.inframe,width=12).pack(side='left',padx=5);ttk.Label(line,text='OUT').pack(side='left');ttk.Entry(line,textvariable=self.outframe,width=12).pack(side='left',padx=5);ttk.Button(line,text='Guardar ajuste y revisar',command=self.adjust).pack(side='left',padx=8)
        ttk.Button(line,text='Marcar clip revisado',command=self.mark_clip).pack(side='left');ttk.Button(line,text='Abrir fuente',command=self.open_source).pack(side='left',padx=8)
        editline=ttk.Frame(cuts);editline.pack(fill='x',pady=(10,0));self.splitframe=tk.StringVar();ttk.Label(editline,text='Dividir en fotograma de fuente').pack(side='left');ttk.Entry(editline,textvariable=self.splitframe,width=12).pack(side='left',padx=5);ttk.Button(editline,text='Dividir tramo',command=self.split_clip).pack(side='left',padx=8);ttk.Button(editline,text='Eliminar tramo seleccionado',command=self.remove_clip).pack(side='left')
        line=ttk.Frame(cuts);line.pack(fill='x',pady=12);self.feedback=tk.StringVar(value='Este comentario tenía que quedarse');options=['Este comentario tenía que quedarse','Este tramo es aburrido','Este corte arruina el susto','Esta frase quedó incompleta','Este empalme es visualmente confuso','Este tipo de ritmo funciona para mí'];ttk.Combobox(line,textvariable=self.feedback,values=options,width=45,state='readonly').pack(side='left');ttk.Button(line,text='Guardar feedback del clip',command=self.store_feedback).pack(side='left',padx=8)
        ttk.Label(cuts,text='Las preferencias keep/protect protegen intervalos futuros de esta fuente. El resto se guarda como ejemplos para revisión.\nPodés configurar reglas globales en config/profiles.json. No hay reentrenamiento automático.',wraplength=1040).pack(anchor='w')
        self.jtree=ttk.Treeview(joins,columns=('n','out','in','state','warnings'),show='headings')
        for key,label,width in [('n','#',40),('out','OUT anterior',110),('in','IN siguiente',110),('state','Estado humano',120),('warnings','Advertencias',650)]: self.jtree.heading(key,text=label);self.jtree.column(key,width=width,stretch=key=='warnings')
        self.jtree.pack(fill='both',expand=True);line=ttk.Frame(joins);line.pack(fill='x',pady=12);ttk.Button(line,text='Ver preview del empalme',command=self.preview).pack(side='left');ttk.Button(line,text='Marcar empalme revisado',command=self.mark_join).pack(side='left',padx=8)
        ttk.Label(joins,text='Los avisos automáticos no verifican calidad narrativa. Escuchá las frases completas y comprobá causa, preparación y reacción.').pack(anchor='w')
        self.log=tk.Text(logframe,bg='#0c1016',fg='#d8e1ef',font=('Consolas',10),wrap='word');self.log.pack(fill='both',expand=True)
        self.install_v3(frame,notebook)
        root.after(150,self.poll)
    def error(self,e): messagebox.showerror('EDITOR ENEERRE',str(e))
    def choose(self):
        p=filedialog.askopenfilename(filetypes=[('Video','*.mp4 *.mkv *.mov *.ts'),('Todos','*.*')])
        if p:self.source.set(p)
    def worker(self,fn):
        if self.busy:return self.error('Ya hay una tarea ejecutándose. Esperá a que termine.')
        self.busy=True;self.status.set('Procesando en CPU. Los resultados de cada etapa se guardan para reanudar.')
        messages=self.messages
        class Writer:
            def write(self,s):messages.put(('log',s))
            def flush(self):pass
        def task():
            try:
                with contextlib.redirect_stdout(Writer()):result=fn()
                messages.put(('done',result))
            except Exception:messages.put(('error',traceback.format_exc()))
        threading.Thread(target=task,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,data=self.messages.get_nowait()
                if kind=='log':self.log.insert('end',data);self.log.see('end')
                if kind=='done':self.busy=False;self.load(data if data.is_file() else data/'plan.json')
                if kind=='error':self.busy=False;self.log.insert('end',data);self.status.set('La tarea se detuvo. Consultá Progreso y errores; podés reanudar.');self.error(data[-2000:])
        except queue.Empty:pass
        self.root.after(150,self.poll)
    def analyze(self):
        try:
            source=self.source.get();target=float(self.target.get());profile=self.profile.get();norm=self.normalize.get()
            if not Path(source).is_file():raise ValueError('Elegí una grabación existente.')
            if not 0<target<1000:raise ValueError('Duración orientativa inválida.')
            self.worker(lambda:process(source,profile,target,norm))
        except Exception as e:self.error(e)
    def open_project(self):
        if self.busy:return
        p=filedialog.askopenfilename(initialdir=ROOT/'projects',filetypes=[('Plan JSON','plan*.json')])
        if p:
            try:self.load(Path(p))
            except Exception as e:self.error(e)
    def load(self,path):
        self.plan=read(path);validate(self.plan);self.plan_path=Path(path).resolve();self.project=self.plan_path.parent;self.source.set(self.plan['source'].get('original',self.plan['source'])['path']);self.profile.set(self.plan.get('profile','TERROR'));self.target.set(str(self.plan.get('target_minutes',15)));self.refresh()
    def refresh(self):
        self.refresh_events()
        self.refresh_micro()
        p=self.plan;self.tree.delete(*self.tree.get_children());self.jtree.delete(*self.jtree.get_children());fps=p['source']['fps']
        for i,c in enumerate(p['clips']):self.tree.insert('','end',iid=str(i),values=(str(i+1)+(' OK' if c.get('reviewed') else ''),c['in'],c['out'],f"{seconds(c['out']-c['in'],fps):.2f}s",c['confidence'],c['reason']))
        for i,j in enumerate(p.get('joins',[])):self.jtree.insert('','end',iid=str(i),values=(j['join'],j['out_frame'],j['in_frame'],'Revisado' if j['verified'] else 'Pendiente','; '.join(j['warnings'])))
        self.status.set(f"WIP · {p['duration_seconds']/60:.2f} min · {len(p['clips'])} clips · {fps} FPS · {sum(not x['verified'] for x in p.get('joins',[]))} empalmes pendientes · {self.project.name}")
    def selection(self,event=None):
        if not self.tree.selection():return
        c=self.plan['clips'][int(self.tree.selection()[0])];self.inframe.set(c['in']);self.outframe.set(c['out']);self.detail.set(f"{seconds(c['in'],self.plan['source']['fps']):.3f}–{seconds(c['out'],self.plan['source']['fps']):.3f}s · "+'; '.join(c['warnings']))
    def persist(self):
        self.validate_semantic_edit(self.plan)
        p=self.plan_path or self.project/'plan.json'
        if p.exists():(self.project/(p.stem+'_manual_'+str(__import__('time').time_ns())+'.json')).write_bytes(p.read_bytes())
        save(p,self.plan)
        if self.plan.get('schema_version')==3 and 'joins' in self.plan:
            from .v3 import reports,compare
            base=read(self.project/('plan_v2.json' if (self.project/'plan_v2.json').exists() else 'plan.json'))
            cat=read(self.project/'v3/micro.json');reports(self.project,base,self.plan,cat,compare(base,self.plan,cat))
    def adjust(self):
        if self.busy or not self.plan or not self.tree.selection():return
        try:
            import copy
            candidate=copy.deepcopy(self.plan);c=candidate['clips'][int(self.tree.selection()[0])];c['in']=int(self.inframe.get());c['out']=int(self.outframe.get());c['reviewed']=False;candidate['origin']='human_adjusted';rebuild(candidate);validate(candidate);self.validate_semantic_edit(candidate)
            audio=read(self.project/'audio.json')['result'];visual=read(self.project/'visual.json')['result'];project=self.project
            def job():
                updated=self.review_candidate(candidate,audio,visual);validate(updated);self.plan=updated;self.persist();return self.plan_path or project/'plan.json'
            self.worker(job)
        except Exception as e:self.error(e)
    def split_clip(self):
        if self.busy or not self.plan or not self.tree.selection():return
        try:
            import copy
            index=int(self.tree.selection()[0]);candidate=copy.deepcopy(self.plan);c=candidate['clips'][index];point=int(self.splitframe.get())
            if not c['in']<point<c['out']:raise ValueError('La división debe quedar dentro del tramo seleccionado.')
            right=copy.deepcopy(c);c['out']=point;right['in']=point;c['reviewed']=False;right['reviewed']=False
            candidate['clips'].insert(index+1,right);candidate['origin']='human_adjusted';rebuild(candidate);validate(candidate);self.validate_semantic_edit(candidate)
            self.plan=candidate;self.persist();self.refresh();self.tree.selection_set(str(index));self.selection()
        except Exception as e:self.error(e)
    def remove_clip(self):
        if self.busy or not self.plan or not self.tree.selection():return
        try:
            import copy
            candidate=copy.deepcopy(self.plan);candidate['clips'].pop(int(self.tree.selection()[0]));candidate['origin']='human_adjusted';rebuild(candidate);validate(candidate);self.validate_semantic_edit(candidate)
            audio=read(self.project/'audio.json')['result'];visual=read(self.project/'visual.json')['result'];project=self.project
            def job():
                updated=self.review_candidate(candidate,audio,visual);validate(updated);self.plan=updated;self.persist();return self.plan_path or project/'plan.json'
            self.worker(job)
        except Exception as e:self.error(e)
    def set_event_status(self,status):
        if self.plan and self.plan.get('schema_version')==3:return self.error('En V3 revisá las unidades en Microselección V3; el catálogo V2 se conserva.')
        if self.busy or not self.etree.selection():return
        try:
            from .semantic import validate_catalog,digest
            path=self.project/'v2'/'events.json';catalog=read(path);eid=self.etree.selection()[0];event=next(e for e in catalog['events'] if e['id']==eid);event['review_status']=status
            event['human_review_action']=status
            if status=='human_confirmed':event['confidence']=max(.6,event['confidence'])
            else:event['essential']=False
            validate_catalog(catalog,read(self.project/'v2'/'evidence.json'),self.plan['source'])
            history=self.project/'v2'/'history';history.mkdir(exist_ok=True);(history/('events_'+digest(path)[:12]+'.json')).write_bytes(path.read_bytes());save(path,catalog);self.refresh_events();self.status.set('Criterio guardado. Planificá V2 para actualizar la selección; V1 permanece igual.')
        except Exception as e:self.error(e)
    def validate_semantic_edit(self,plan):
        if plan.get('schema_version')==3:
            from .micro import audit_micro
            from .semantic import digest
            path=self.project/'v3/micro.json'
            if plan.get('micro_catalog_sha256') and digest(path)!=plan['micro_catalog_sha256']:raise ValueError('Cambió la microselección. Generá V3 antes de ajustar/exportar.')
            audit=audit_micro(plan,read(path))
            if not audit['ok']:raise ValueError('Se pierde información, preparación o puente: '+str(audit['violations']))
            plan['micro_audit']=audit;return
        if plan.get('schema_version')!=2:return
        from .editorial import audit_plan
        from .semantic import digest
        path=self.project/'v2'/'events.json'
        if plan.get('semantic_catalog_sha256') and digest(path)!=plan['semantic_catalog_sha256']:raise ValueError('Cambió el catálogo. Planificá V2 de nuevo antes de exportar o ajustar este plan.')
        catalog=read(path);audit=audit_plan(plan,catalog)
        if not audit['ok']:raise ValueError('El ajuste elimina un acontecimiento o su contexto: '+str(audit['violations'])+'. Revisá los intervalos del catálogo si querés cambiar esa protección.')
        plan['semantic_audit']=audit
    def review_candidate(self,candidate,audio,visual):
        if candidate.get('schema_version')==3:
            from .v3 import review_micro
            baseline=read(self.project/('plan_v2.json' if (self.project/'plan_v2.json').exists() else 'plan.json'))
            return review_micro(candidate,read(self.project/'v3/micro.json'),audio,visual,self.project/'v3/previews',baseline,True)
        if candidate.get('schema_version')==2:
            from .v2 import review_semantic
            return review_semantic(candidate,read(self.project/'v2'/'events.json'),audio,visual,self.project/'v2'/'previews',read(self.project/'plan.json'),True)
        return review(candidate,audio,visual,self.project,True)
    def generate_v2(self):
        if self.busy:return
        if not self.project:return self.error('Abrí un proyecto ya analizado para reutilizar su caché.')
        from .semantic import prepare_review
        from .v2 import generate
        project=self.project
        try:
            path=prepare_review(project)
            if not read(path)['events']:return self.error('Se preparó el registro de evidencia. Hace falta revisar acontecimientos o configurar un modelo Ollama local antes de planificar. Abrí el registro para continuar.')
            target=float(self.target.get());self.worker(lambda:generate(project,target))
        except Exception as e:self.error(e)
    def open_events(self):
        if self.project:
            from .semantic import prepare_review
            os.startfile(prepare_review(self.project))
    def open_comparison(self):
        if self.project and (self.project/'ANALISIS_NARRATIVO.md').exists():os.startfile(self.project/'ANALISIS_NARRATIVO.md')
        else:self.error('Primero generá una propuesta V2.')
    def refresh_events(self):
        self.etree.delete(*self.etree.get_children());self.eventdetail.delete('1.0','end');self.events_by_id={}
        if self.plan and self.plan.get('schema_version')==3:return self.refresh_v3_events()
        if not self.project or not (self.project/'v2'/'events.json').exists():return
        from .editorial import audit_plan
        from .v2 import tc
        catalog=read(self.project/'v2'/'events.json');audit=audit_plan(self.plan,catalog);states={r['id']:r for r in audit['events']}
        for e in catalog['events']:
            self.events_by_id[e['id']]=e;state=states[e['id']];label='Completo' if state['complete'] else 'Parcial' if state['coverage'] else 'Ausente'
            if e['essential']:label+=' · obligatorio'
            self.etree.insert('','end',iid=e['id'],values=(e['title'],tc(e['start']),e['kind'],label,e['confidence'],', '.join(e['dependencies'])))
    def event_selection(self,event=None):
        if not self.etree.selection():return
        e=self.events_by_id[self.etree.selection()[0]];self.eventdetail.delete('1.0','end');self.eventdetail.insert('end',e['description']+'\n\nEstado semántico: '+e['review_status']+' · Voz: '+str(e['attribution'])+'\nDependencias: '+', '.join(e['dependencies'])+'\nEvidencia: '+', '.join(e['evidence_ids'])+'\nDudas: '+' '.join(e['uncertainties']))
    def mark_clip(self):
        if self.busy or not self.plan or not self.tree.selection():return
        self.plan['origin']='human_adjusted';self.plan['clips'][int(self.tree.selection()[0])]['reviewed']=True;self.persist();self.refresh()
    def mark_join(self):
        if self.busy or not self.plan or not self.jtree.selection():return
        self.plan['origin']='human_adjusted';self.plan['joins'][int(self.jtree.selection()[0])]['verified']=True;self.persist();self.refresh()
    def preview(self):
        if not self.plan or not self.jtree.selection():return
        j=self.plan['joins'][int(self.jtree.selection()[0])];p=j.get('preview')
        if p and Path(p).exists():os.startfile(p)
        else:self.error('Preview no disponible. Guardá un ajuste para regenerar la revisión.')
    def open_source(self):
        if self.plan:os.startfile(self.plan['source']['path'])
    def folder(self):os.startfile(self.project or ROOT/'projects')
    def export(self):
        if self.busy or not self.plan:return
        p=filedialog.asksaveasfilename(initialdir=self.project,initialfile=self.plan['name']+'.xml',defaultextension='.xml',filetypes=[('Premiere XMEML','*.xml')])
        if p:
            try:self.persist();export_xml(self.plan,p);messagebox.showinfo('XML exportado','XML validado. La importación V1 fue confirmada por el usuario; validar esta nueva versión en Premiere.\n'+p)
            except Exception as e:self.error(e)
    def store_feedback(self):
        if not self.plan or not self.tree.selection():return
        c=self.plan['clips'][int(self.tree.selection()[0])];text=self.feedback.get();action='keep' if text.startswith('Este comentario') else 'protect' if 'susto' in text or 'incompleta' in text else 'example';p=ROOT/'config'/'feedback.json';items=read(p) if p.exists() else [];items.append(dict(source_id=self.plan['source']['id'],original_id=self.plan['source'].get('original',self.plan['source'])['id'],start=seconds(c['in'],self.plan['source']['fps']),end=seconds(c['out'],self.plan['source']['fps']),action=action,text=text));save(p,items);messagebox.showinfo('Feedback guardado','Preferencia guardada en config/feedback.json.')

def main():
    root=tk.Tk();app=App(root)
    plans=list((ROOT/'projects').glob('*/plan_v3.json')) or list((ROOT/'projects').glob('*/plan_v2.json')) or list((ROOT/'projects').glob('*/plan.json'))
    if plans:
        try:app.load(max(plans,key=lambda p:p.stat().st_mtime_ns))
        except Exception as e:app.status.set('No se pudo abrir el último proyecto: '+str(e))
    root.mainloop()
if __name__=='__main__':main()
