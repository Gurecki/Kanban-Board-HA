import { LitElement, css, html, nothing } from 'lit';
import { Archive, Lock, LockOpen, Paperclip, MessageSquare, RotateCcw } from 'lucide';
import { Bell, CircleCheck, Repeat, House, Sprout, ShoppingCart, Briefcase, Heart, Star, Wrench, Copy, ChevronRight, ChevronLeft, List, History } from 'lucide';
import { keyed } from 'lit/directives/keyed.js';
import { CalendarDays, ChevronDown, Columns3, GripVertical, Menu, Pencil, Plus, RefreshCw, Trash2, X, type IconNode } from 'lucide';
import Sortable from 'sortablejs';
import { styles } from './styles';

type Named = { id: string; name: string };
type Step = { name: string; done: boolean };
type Label = { name:string; color:string };
type Task = Named & { description: string; priority: string; due: string; people: string[]; reminder?: string; repeat?: string; checklist?: Step[]; labels?: Label[];
  archived?:boolean; files?:Named[]; comments?:{author:string; at:string; text:string}[] };
type Column = Named & { tasks: Task[]; done?: boolean; color?:string; icon?:string };
const completed = (column: Column) => column.done ?? (column.name.trim().toLowerCase() === 'done');
type Board = Named & { color: string; columns: Column[]; icon?:string; background?:string; locked?:boolean; opacity?:number; blur?:number };
type Activity = { board:string; task:string; actor:string; action:string; name:string; column:string; at:string };
type Row = {task:Task; column:Column};
const views = {Board:Columns3, List, Calendar:CalendarDays, Activity:History, Archive};
type Extras = { taskId?:string; comment?:string; upload?:{name:string; data:string} };
const dateKey = (date:Date) => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
type Snapshot = { revision: number; boards: Board[]; activity?:Activity[] };
type Hass = {
  config?: { time_zone: string };
  user?: { id: string };
  connection?: { subscribeEvents(callback: (event: {data: {revision:number}}) => void, type: string): Promise<() => void> };
  states: Record<string, { attributes: { friendly_name?: string; entity_picture?: string; user_id?: string; supported_features?:number } }>;
  callService?(domain:string, service:string, data:Record<string,string>):Promise<unknown>;
  callApi<T = Snapshot>(method: string, path: string, data?: Snapshot & Extras): Promise<T>;
};
type Editor = { kind: 'board' | 'column' | 'task'; item?: Board | Column | Task; column?: Column; checklist?: Step[]; labels?:Label[]; due?:string };
const colors = ['teal', 'blue', 'rose', 'gold', 'neutral', 'mint', 'violet', 'coral', 'sky', 'lime'];
const symbols:Record<string, IconNode> = {board:Columns3, home:House, garden:Sprout, shopping:ShoppingCart, work:Briefcase, heart:Heart, star:Star, tools:Wrench};
const presets = [{name:'Shopping',color:'gold'}, {name:'Cleaning',color:'sky'}, {name:'Garden',color:'mint'}, {name:'Work',color:'violet'}];
const id = () => Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const icon = (nodes: IconNode) => {
  const element = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  element.setAttribute('viewBox', '0 0 24 24');
  element.setAttribute('aria-hidden', 'true');
  for (const [tag, attrs] of nodes) {
    const child = document.createElementNS(element.namespaceURI, tag);
    for (const [key, value] of Object.entries(attrs)) child.setAttribute(key, String(value));
    element.append(child);
  }
  return element;
};
const endpoint = 'kanban_home/boards';

async function backgroundImage(file: File) {
  const image = await createImageBitmap(file);
  try {
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Canvas unavailable');
    for (const limit of [1600, 1200, 800, 480]) {
      const scale = Math.min(1, limit / Math.max(image.width, image.height));
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      context.fillStyle = 'white';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      const data = canvas.toDataURL('image/jpeg', 0.8);
      if (data.startsWith('data:image/jpeg;base64,') && data.length <= 350000) return data;
    }
    throw new Error('Image too large');
  } finally { image.close(); }
}

function watchBoards(api: Hass, refresh: (revision?:number) => void) {
  let active = true;
  let unsubscribe: (() => void) | undefined;
  const check = () => refresh();
  const timer = window.setInterval(check, 60000);
  window.addEventListener('online', check);
  window.addEventListener('focus', check);
  api.connection?.subscribeEvents(event => {
    if (active) refresh(event.data.revision);
  }, 'kanban_home_changed').then(stop => {
    if (active) unsubscribe = stop;
    else stop();
  }).catch(() => console.warn('SmartBoard Home: live updates unavailable; checking every minute.'));
  return () => {
    active = false;
    unsubscribe?.();
    window.clearInterval(timer);
    window.removeEventListener('online', check);
    window.removeEventListener('focus', check);
  };
}

class KanbanHome extends LitElement {
  static styles = styles;
  static properties = { narrow: {}, snapshot: { state: true }, selected: { state: true },
    editor: { state: true }, error: { state: true }, busy: { state: true }, redraw: { state: true },
    filter: { state:true }, pendingRevision: { state:true }, hideDone:{state:true}, photo:{state:true},
    view:{state:true}, collapsed:{state:true}, day:{state:true} };
  private view = 'Board';
  private collapsed = new Set<string>();
  private day = dateKey(new Date());
  narrow = false;
  private api!: Hass;
  private snapshot?: Snapshot;
  private selected = new URLSearchParams(location.search).get('board') ?? '';
  private editor?: Editor;
  private error = '';
  private busy = false;
  private redraw = 0;
  private sorters: Sortable[] = [];
  private cancelPress?: () => void;
  private skipTaskClick = false;
  private filter = new URLSearchParams(location.search).get('person') ?? '';
  private hideDone = false;
  private positions = new Map<string, number[]>();
  private positionKey = '';
  private previewUrl = '';
  private photo?:{id:string; url:string};
  private stopWatching?: () => void;
  private pendingRevision = -1;
  private dragging = false;

  private get myPerson() {
    return this.api.user && Object.keys(this.api.states).find(key => key.startsWith('person.') &&
      this.api.states[key].attributes.user_id === this.api.user!.id);
  }

  private watch() {
    this.stopWatching?.();
    this.stopWatching = watchBoards(this.api, revision => {
      if (revision !== undefined) this.pendingRevision = Math.max(this.pendingRevision, revision);
      else if (!this.editor && !this.busy && !this.dragging && !this.cancelPress) void this.refresh(true);
    });
    void this.refresh();
  }

  set hass(value: Hass) {
    const previous = this.api;
    this.api = value;
    if (!previous && (!this.filter.startsWith('person.') || !value.states[this.filter])) this.filter = '';
    if (this.isConnected && (!previous || previous.connection !== value.connection)) this.watch();
    if (previous && (previous.user?.id !== value.user?.id || Object.keys(value.states).length !== Object.keys(previous.states).length ||
      Object.keys(value.states).some(key => key.startsWith('person.') && value.states[key] !== previous.states[key]))) this.requestUpdate();
  }

  private get board() {
    return this.snapshot?.boards.find(board => board.id === this.selected) ?? this.snapshot?.boards[0];
  }

  private checking = false;
  private async refresh(background = false) {
    if (this.busy || this.editor || this.checking) return;
    this.checking = true;
    this.pendingRevision = -1;
    if (!background) this.busy = true;
    try {
      const latest = await this.api.callApi('GET', endpoint);
      if (!this.snapshot || latest.revision > this.snapshot.revision) {
        if (this.editor || this.dragging || this.cancelPress || (background && this.busy)) {
          this.pendingRevision = Math.max(this.pendingRevision, latest.revision);
        } else this.snapshot = latest;
      }
      if (!background) this.error = '';
    } catch { if (!background) this.error = 'Could not load boards. Check your connection and refresh.'; }
    finally {
      this.checking = false;
      if (!background) this.busy = false;
      this.requestUpdate();
    }
  }

  private async save(change: (boards: Board[], board: Board) => void, select?: string, extras: Extras = {}) {
    if (this.busy || !this.snapshot) return;
    const next = structuredClone(this.snapshot);
    change(next.boards, next.boards.find(board => board.id === this.board?.id)!);
    this.busy = true;
    try {
      this.snapshot = await this.api.callApi('POST', endpoint, {...next, ...extras});
      if (select) this.selected = select;
      this.editor = undefined;
      this.error = '';
    } catch {
      this.redraw++;
      this.error = 'Save failed. Another device may have made changes. Close the editor and refresh before retrying.';
    } finally { this.busy = false; }
  }

  connectedCallback() {
    super.connectedCallback();
    this.redraw++;
    if (this.api) this.watch();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this.stopWatching?.();
    this.clearSorters();
    this.releasePreview();
  }

  private releasePreview() {
    if (this.previewUrl) URL.revokeObjectURL(this.previewUrl);
    this.previewUrl = '';
    if (this.photo) URL.revokeObjectURL(this.photo.url);
    this.photo = undefined;
  }

  private scrollAreas() {
    return Array.from(this.renderRoot.querySelectorAll<HTMLElement>('.scroll,.lanes,section'));
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>) {
    if (this.positionKey && (changed.has('snapshot') || this.positionKey !== `${this.board?.id}:${this.view}`)) {
      this.positions.set(this.positionKey, this.scrollAreas().flatMap(area => [area.scrollLeft, area.scrollTop]));
    }
  }

  private clearSorters() {
    this.cancelPress?.();
    this.sorters.splice(0).forEach(sorter => sorter.destroy());
  }

  protected updated(changed: Map<PropertyKey, unknown>) {
    const key = `${this.board?.id}:${this.view}`;
    if (this.positionKey !== key || changed.has('snapshot')) {
      this.positionKey = key;
      const position = this.positions.get(key) ?? [];
      this.scrollAreas().forEach((area, i) => area.scrollTo(position[2*i] ?? 0, position[2*i+1] ?? 0));
    }
    if (!this.editor) this.releasePreview();
    if (this.editor && changed.has('editor')) {
      const dialog = this.renderRoot.querySelector('dialog');
      if (!dialog?.open) dialog?.showModal();
    }
    if (this.isConnected && !this.dragging && !this.cancelPress && this.pendingRevision > (this.snapshot?.revision ?? -1)) void this.refresh(true);
    if (['snapshot', 'selected', 'redraw', 'filter', 'view'].some(key => changed.has(key))) {
      this.clearSorters();
      const lanes = this.renderRoot.querySelector<HTMLElement>('.lanes');
      if (!lanes) return;
      const options = { animation: 150, delayOnTouchOnly: true, delay: 180, touchStartThreshold: 5,
        onStart: () => { this.dragging = true; this.cancelPress?.(); } };
      this.sorters.push(new Sortable(lanes, { ...options, handle: '.grip', draggable: 'section',
        onEnd: event => this.move(event, true) }));
      const handle = matchMedia('(any-pointer: coarse)').matches ? '.task-grip' : '.task';
      lanes.querySelectorAll<HTMLElement>('.tasks').forEach(list => {
        this.sorters.push(new Sortable(list, { ...options, group: 'tasks', draggable: '.task-row', handle,
          onEnd: event => this.move(event, false) }));
      });
    }
    this.sorters.forEach(sorter => sorter.option('disabled', this.busy || !!this.board?.locked));
  }

  private move(event: Sortable.SortableEvent, columns: boolean) {
    this.dragging = false;
    this.requestUpdate();
    const { oldDraggableIndex: from, newDraggableIndex: to } = event;
    if (from == null || to == null || (from === to && event.from === event.to)) return;
    const source = event.from.dataset.id;
    const target = event.to.dataset.id;
    void this.save((_, board) => {
      if (columns) board.columns.splice(to, 0, ...board.columns.splice(from, 1));
      else {
        const tasks = (key?: string) => board.columns.find(column => column.id === key)!.tasks;
        const index = tasks(source).findIndex(task => task.id === event.item.dataset.task);
        if (index < 0) return;
        const [moved] = tasks(source).splice(index, 1);
        const next = event.item.nextElementSibling as HTMLElement | null;
        const insert = tasks(target).findIndex(task => task.id === next?.dataset.task);
        tasks(target).splice(insert < 0 ? tasks(target).length : insert, 0, moved);
      }
    });
  }

  private async submit(event: SubmitEvent) {
    event.preventDefault();
    if (this.busy) return;
    const form = new FormData(event.target as HTMLFormElement);
    const field = (key: string) => String(form.get(key) ?? '').trim();
    const { kind, item, column } = this.editor!;
    if (kind !== 'board' && this.board?.locked) return;
    if (kind === 'column' && !form.has('done') && (item as Column | undefined)?.tasks.some(task => task.archived)) {
      this.error = 'Restore archived tasks before reopening this column.';
      return;
    }
    let background = field('background');
    const upload = form.get('upload');
    if (upload instanceof File && upload.name) {
      this.busy = true;
      try {
        background = await backgroundImage(upload);
      } catch {
        this.error = 'Could not process this image. Try a smaller JPEG, PNG or WebP file.';
        return;
      } finally { this.busy = false; }
    } else if (kind === 'board' && !background && form.has('keepUpload')) {
      background = (item as Board).background!;
    }
    if (kind === 'task') {
      if (!field('due') && (field('repeat') || field('reminder'))) {
        this.error = 'Choose a due date for repeats and reminders.';
        return;
      }
      if (field('reminder') && !form.has('people')) {
        this.error = 'Assign at least one person to receive the reminder.';
        return;
      }
    }
    const copying = event.submitter?.id === 'copy-task';
    const labels = this.editor!.labels ?? (item as Task)?.labels ?? [];
    const entry = { id: copying ? id() : item?.id ?? id(), name: copying ? `Copy of ${field('name')}`.slice(0,150) : field('name') };
    const extras: Extras = {};
    if (kind === 'task') {
      extras.taskId = entry.id;
      if (field('comment')) extras.comment = field('comment');
      const file = form.get('file');
      if (file instanceof File && file.name) {
        if (!file.size || file.size > 5 * 1024 * 1024 || file.name.length > 255) {
          this.error = 'Choose a non-empty file up to 5 MB with a name up to 255 characters.';
          return;
        }
        this.busy = true;
        try {
          const bytes = new Uint8Array(await file.arrayBuffer());
          let binary = '';
          for (let i = 0; i < bytes.length; i += 8192) binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
          extras.upload = {name:file.name, data:btoa(binary)};
        } catch {
          this.error = 'Could not read this attachment.';
          return;
        } finally { this.busy = false; }
      }
    }
    void this.save((boards, board) => {
      if (kind === 'board') {
        const details = { ...entry, color: field('color'), icon:field('icon'), background, opacity:Number(field('opacity')), blur:Number(field('blur')) };
        if (item) Object.assign(board, details);
        else boards.push({ ...details, columns: ['To do', 'In progress', 'Done'].map(name => ({ id: id(), name, tasks: [] })) });
      } else if (kind === 'column') {
        const details = { ...entry, done: form.has('done'), color:field('color'), icon:field('icon') };
        if (item) Object.assign(board.columns.find(current => current.id === item.id)!, details);
        else board.columns.push({ ...details, tasks: [] });
      } else {
        const current = copying ? undefined : item as Task | undefined;
        const task = { ...entry, labels, comments:current?.comments ?? [],
          files:(current?.files ?? []).filter(file => !form.getAll('removeFile').includes(file.id)),
          description: field('description'), priority: field('priority'),
          due: field('due'), people: form.getAll('people').map(String),
          reminder: field('reminder'), repeat: field('repeat'),
          checklist: this.steps().map(step => ({ ...step, name:step.name.trim() })) };
        const target = board.columns.find(current => current.id === field('column'))!;
        if (copying) target.tasks.push(task);
        else if (item && target.id === column?.id) target.tasks[target.tasks.findIndex(current => current.id === item.id)] = task;
        else {
          if (item) {
            const source = board.columns.find(current => current.id === column?.id)!;
            source.tasks = source.tasks.filter(current => current.id !== item.id);
          }
          target.tasks.push(task);
        }
      }
    }, kind === 'board' ? entry.id : undefined, extras);
  }

  private deleteItem({ kind, item, column }: Editor) {
    if (!confirm(`Delete ${kind} "${item!.name}"${kind === 'task' ? '' : ' and everything in it'}? This cannot be undone.`)) return;
    if (kind === 'board' && !confirm(`Permanently delete "${item!.name}"? All columns, tasks and board history will be lost.`)) return;
    void this.save((boards, board) => {
      const drop = (items: Named[]) => items.splice(items.findIndex(current => current.id === item!.id), 1);
      if (kind === 'board') drop(boards);
      else if (kind === 'column') drop(board.columns);
      else drop(board.columns.find(current => current.id === column?.id)!.tasks);
    });
  }

  private person(key: string) { return this.api.states[key]?.attributes.friendly_name ?? key; }

  private steps() {
    return this.editor?.checklist ?? (this.editor?.item as Task | undefined)?.checklist ?? [];
  }

  private checklist() {
    const steps = this.steps();
    const update = (checklist: Step[]) => this.editor = { ...this.editor!, checklist };
    return html`<fieldset><legend>Checklist</legend>
      ${steps.map((step, index) => html`<div class="step">
        <input type="checkbox" aria-label=${`Complete step ${index + 1}`} .checked=${step.done}
          @change=${() => update(steps.map(current => current === step ? {...step, done:!step.done} : current))}>
        <input aria-label=${`Step ${index + 1} name`} required pattern=".*\\S.*" maxlength="150" .value=${step.name}
          @input=${(event: Event) => update(steps.map(current => current === step ? {...step, name:(event.target as HTMLInputElement).value} : current))}>
        <button type="button" title="Remove step" @click=${() => update(steps.filter(current => current !== step))}>${icon(X)}</button>
      </div>`)}
      <button type="button" ?disabled=${steps.length >= 100} @click=${async () => {
        update([...steps, {name:'', done:false}]);
        await this.updateComplete;
        this.renderRoot.querySelector<HTMLInputElement>('.step:last-of-type input[required]')?.focus();
      }}>${icon(Plus)} Add step</button></fieldset>`;
  }

  private preview(event: Event) {
    const input = event.target as HTMLInputElement;
    const form = input.form!;
    const image = form.querySelector<HTMLImageElement>('.preview img')!;
    const link = form.querySelector<HTMLInputElement>('[name=background]')!;
    const upload = form.querySelector<HTMLInputElement>('[name=upload]')!;
    if (input === link) upload.value = '';
    if (input === upload && upload.files?.length) link.value = '';
    if (input === link || input === upload) this.releasePreview();
    if (upload.files?.length && !this.previewUrl) this.previewUrl = URL.createObjectURL(upload.files[0]);
    const values = new FormData(form);
    const src = this.previewUrl || (link.validity.valid && link.value) ||
      (values.has('keepUpload') ? this.board?.background : '');
    if (src) image.src = src;
    else image.removeAttribute('src');
    image.style.opacity = String(Number(values.get('opacity')) / 100);
    image.style.filter = `blur(${values.get('blur')}px)`;
    image.parentElement!.className = `preview ${values.get('color')}`;
  }

  private appearance(board?: Board) {
    const uploaded = board?.background?.startsWith('data:');
    return html`<div class="appearance" @input=${this.preview}><fieldset><legend>Board icon</legend>${Object.entries(symbols).map(([key, symbol]) => html`
      <label class="symbol" title=${key}><input type="radio" name="icon" value=${key} aria-label=${key} .checked=${key === (board?.icon ?? 'board')}>${icon(symbol)}</label>`)}</fieldset>
      <fieldset><legend>Background color</legend>${colors.map(color => html`<input type="radio" title=${color} aria-label=${color} name="color" value=${color} class=${color} .checked=${color === (board?.color ?? 'teal')}>`)}</fieldset>
      <label>Background image URL<input name="background" placeholder="/local/board.jpg or https://..." maxlength="2048" pattern="(?:/local/|https://).+" .value=${uploaded ? '' : board?.background ?? ''}></label>
      <label>Or upload an image<input type="file" name="upload" accept="image/jpeg,image/png,image/webp"></label>
      ${uploaded ? html`<label class="person"><input type="checkbox" name="keepUpload" checked>Keep current upload unless replaced</label>` : nothing}
      <div class=${`preview ${board?.color ?? 'teal'}`}><img alt="" referrerpolicy="no-referrer" src=${board?.background || nothing}
        style=${`opacity:${(board?.opacity ?? 25)/100};filter:blur(${board?.blur ?? 0}px)`}></div>
      <div class="pair"><label>Opacity<input type="range" name="opacity" min="0" max="100" .value=${String(board?.opacity ?? 25)}></label>
        <label>Blur<input type="range" name="blur" min="0" max="24" .value=${String(board?.blur ?? 0)}></label></div></div>`;
  }

  private async download(file:Named, preview = false) {
    const editor = this.editor;
    if (preview && this.photo?.id === file.id) {
      this.releasePreview();
      return;
    }
    try {
      const {data} = await this.api.callApi<{data:string}>('GET', `${endpoint}?file=${file.id}`);
      if (!editor || editor !== this.editor) return;
      const bytes = Uint8Array.from(atob(data), char => char.charCodeAt(0));
      if (preview) {
        this.releasePreview();
        this.photo = {id:file.id, url:URL.createObjectURL(new Blob([bytes]))};
        return;
      }
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([bytes], {type:'application/octet-stream'}));
      link.download = file.name;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch { this.error = 'Could not download the attachment.'; }
  }

  private collaboration(task?:Task, readOnly = false) {
    return html`<fieldset><legend>Attachments</legend>
      ${task?.files?.map(file => html`<div class="file">
        <button type="button" @click=${() => this.download(file)}>${icon(Paperclip)} ${file.name}</button>
        ${/\.(png|jpe?g|webp|gif|avif)$/i.test(file.name) ? html`<button type="button" @click=${() => this.download(file,true)}>${this.photo?.id === file.id ? 'Hide' : 'View'}</button>` : nothing}
        ${readOnly ? nothing : html`<label class="person"><input type="checkbox" name="removeFile" value=${file.id}>Remove</label>`}
      </div>${this.photo?.id === file.id ? html`<img class="photo" alt=${file.name} src=${this.photo.url} @error=${() => this.error = 'Cannot preview this photo. Download it to open it.'}>` : nothing}`)}
      ${readOnly ? nothing : html`<label>Add file or photo (5 MB max, one per save)<input type="file" name="file"></label>`}
      </fieldset><fieldset><legend>Comments</legend>
      ${task?.comments?.map(comment => html`<div class="comment"><strong>${comment.author}</strong> ${new Date(comment.at).toLocaleString()}<div>${comment.text}</div></div>`)}
      ${readOnly ? nothing : html`<label>Add comment<textarea name="comment" maxlength="2000" rows="2"></textarea></label>`}</fieldset>`;
  }

  private labelPicker(task?:Task) {
    const selected = this.editor!.labels ?? task?.labels ?? [];
    const choices = new Map<string,Label>();
    for (const label of [...presets, ...this.board!.columns.flatMap(column => column.tasks.flatMap(current => current.labels ?? [])), ...selected]) {
      choices.set(label.name.toLowerCase(), label);
    }
    const update = (labels:Label[]) => this.editor = {...this.editor!, labels};
    return html`<fieldset><legend>Labels</legend><div class="tags">${Array.from(choices.values(), label => {
      const active = selected.some(current => current.name === label.name);
      return html`<button type="button" class=${`tag ${label.color}`} aria-pressed=${active} ?disabled=${!active && selected.length >= 12}
        @click=${() => update(active ? selected.filter(current => current.name !== label.name) : [...selected,label])}>${label.name}</button>`;
    })}</div><div class="step"><input aria-label="New label" name="tag" placeholder="New label" maxlength="32">
      <select aria-label="Label color" name="tagColor">${colors.map(color => html`<option>${color}</option>`)}</select>
      <button type="button" title="Add label" ?disabled=${selected.length >= 12} @click=${(event:Event) => {
        const form = (event.currentTarget as HTMLButtonElement).form!;
        const input = form.elements.namedItem('tag') as HTMLInputElement;
        const name = input.value.trim();
        if (!name) return;
        const color = (form.elements.namedItem('tagColor') as HTMLSelectElement).value;
        update([...selected.filter(label => label.name.toLowerCase() !== name.toLowerCase()),{name,color}]);
        input.value = '';
      }}>${icon(Plus)}</button></div></fieldset>`;
  }

  private tags(task:Task) {
    return task.labels?.length ? html`<span class="tags">${task.labels.map(label => html`<span class=${`tag ${label.color}`}>${label.name}</span>`)}</span>` : nothing;
  }

  private exportCalendar(task:Task) {
    const end = new Date(`${task.due}T12:00:00`);
    end.setDate(end.getDate()+1);
    const until = dateKey(end);
    const params = new URLSearchParams({action:'TEMPLATE', text:task.name, dates:`${task.due}/${until}`.replace(/-/g,'')});
    const calendars = Object.keys(this.api.states).filter(key => key.startsWith('calendar.') &&
      ((this.api.states[key].attributes.supported_features ?? 0) & 1));
    const send = async (event:Event) => {
      const button = event.currentTarget as HTMLButtonElement;
      const calendar = button.form!.elements.namedItem('calendar') as HTMLSelectElement;
      button.disabled = true;
      try {
        await this.api.callService!('calendar','create_event',{entity_id:calendar.value,summary:task.name,start_date:task.due,end_date:until});
        button.textContent = 'Added';
        calendar.disabled = true;
      } catch {
        button.disabled = false;
        this.error = 'Could not create the calendar event. Check calendar access.';
      }
    };
    return html`<details><summary>Add to calendar · ${task.due}</summary>
      <a href=${`https://calendar.google.com/calendar/render?${params}`} target="_blank" rel="noopener noreferrer">Open in Google Calendar</a>
      ${this.api.callService && calendars.length ? html`<div class="step">
        <select aria-label="Calendar" name="calendar">${calendars.map(key => html`<option value=${key}>${this.person(key)}</option>`)}</select>
        <button type="button" @click=${send}>${icon(CalendarDays)} Add event</button></div>` : nothing}
    </details>`;
  }

  private dialog({ kind, item, column }: Editor) {
    const task = item as Task | undefined;
    const lane = item as Column | undefined;
    if (kind === 'task' && task && (this.board?.locked || task.archived)) {
      return html`<dialog @cancel=${() => this.editor = undefined}><form>
        <header><h2>${task.name}</h2><button type="button" title="Close" @click=${() => this.editor = undefined}>${icon(X)}</button></header>
        <div class="comment">${task.description}</div>${this.tags(task)}
        ${task.checklist?.map(step => html`<label class="person"><input disabled type="checkbox" .checked=${step.done}>${step.name}</label>`)}
        ${this.collaboration(task,true)}${this.notice()}</form></dialog>`;
    }
    const people = new Set([...Object.keys(this.api.states).filter(key => key.startsWith('person.')), ...(task?.people ?? [])]);
    const title = `${item ? 'Edit' : 'New'} ${kind}`;
    return html`<dialog aria-label=${title} @cancel=${(event: Event) => {
      if (event.target !== event.currentTarget) return;
      event.preventDefault();
      if (!this.busy) this.editor = undefined;
    }}>
      <form @submit=${this.submit} @input=${() => this.error = ''}>
        <header><h2>${title}</h2><button type="button" title="Close" ?disabled=${this.busy} @click=${() => this.editor = undefined}>${icon(X)}</button></header>
        <label>${kind === 'task' ? 'Title' : 'Name'}<input autofocus required pattern=".*\\S.*" maxlength="150" name="name" .value=${item?.name ?? ''}></label>
        ${kind === 'board' ? this.appearance(item as Board | undefined) : nothing}
        ${kind === 'column' ? html`<fieldset><legend>Column color</legend>
          ${colors.map(color => html`<input type="radio" name="color" aria-label=${color} title=${color} class=${color} value=${color} .checked=${lane?.color === color}>`)}</fieldset>
          <label>Column icon<select name="icon"><option value="">Automatic</option>${Object.keys(symbols).map(key => html`<option ?selected=${lane?.icon === key}>${key}</option>`)}</select></label>
          <label class="person"><input name="done" type="checkbox" .checked=${lane ? completed(lane) : false}>Completed column</label>
          ${lane?.tasks.some(task => task.archived) ? html`<small>Restore archived tasks before changing this to an open column.</small>` : nothing}` : nothing}
        ${kind === 'task' ? html`
          <label>Description<textarea rows="3" maxlength="10000" name="description" .value=${task?.description ?? ''}></textarea></label>
          ${this.checklist()}
          ${this.labelPicker(task)}
          ${this.collaboration(task)}
          <label>Column<select name="column">${this.board!.columns.map(current => html`<option value=${current.id} ?selected=${current.id === column?.id}>${current.name}</option>`)}</select></label>
          <div class="pair"><label>Priority<select name="priority">${['Low','Medium','High'].map(level => html`<option ?selected=${level === (task?.priority ?? 'Medium')}>${level}</option>`)}</select></label>
          <label>Due date<input type="date" name="due" .value=${task?.due ?? this.editor?.due ?? ''}></label></div>
          ${task?.due ? this.exportCalendar(task) : nothing}
          <div class="pair"><label>Repeat<select name="repeat"><option value="">Never</option>
            ${['Daily','Weekly','Monthly'].map(period => html`<option value=${period.toLowerCase()} ?selected=${period.toLowerCase() === task?.repeat}>${period}</option>`)}</select></label>
          <label>Reminder time<input type="time" name="reminder" .value=${task?.reminder ?? ''}></label></div>
          ${this.api.config?.time_zone ? html`<small>Due date reminder: ${this.api.config.time_zone}</small>` : nothing}
          <fieldset><legend>Assigned to</legend>${people.size ? [...people].map(key => html`<label class="person"><input type="checkbox" name="people" value=${key} .checked=${task ? task.people.includes(key) : key === this.filter}>${this.person(key)}</label>`) : 'No Home Assistant persons found.'}</fieldset>` : nothing}
        ${this.pendingRevision > (this.snapshot?.revision ?? -1) ? html`<div role="alert">The board changed elsewhere. Keep a copy of your edits and close to reload.</div>` : nothing}
        ${this.notice()}
        <footer>${item ? html`<button type="button" title=${`Delete ${kind}`} class="danger" ?disabled=${this.busy} @click=${() => this.deleteItem(this.editor!)}>${icon(Trash2)}</button>` : nothing}
        <button class="primary" ?disabled=${this.busy}>${this.busy ? 'Saving...' : item ? 'Save changes' : `Create ${kind}`}</button>
        ${kind === 'task' && item ? html`<button id="copy-task" title="Copy task" aria-label="Copy task" ?disabled=${this.busy}>${icon(Copy)}</button>` : nothing}</footer>
      </form></dialog>`;
  }

  private notice() { return this.error ? html`<div role="alert">${this.error}</div>` : nothing; }

  private complete(task: Task, column: Column) {
    if (completed(column)) return;
    if (!this.board?.columns.some(completed)) {
      this.error = 'Mark a column as completed before finishing a task.';
      return;
    }
    void this.save((_, board) => {
      const source = board.columns.find(current => current.id === column.id)!;
      source.tasks = source.tasks.filter(current => current.id !== task.id);
      board.columns.find(completed)!.tasks.push(task);
    });
  }

  private archive(task?:Task) {
    if (!task && !confirm('Archive all completed tasks on this board, including filtered tasks?')) return;
    void this.save((_, board) => {
      for (const column of board.columns.filter(completed)) {
        for (const current of column.tasks) {
          if (!task || current.id === task.id) current.archived = !task?.archived;
        }
      }
    });
  }

  private late(task:Task, column:Column) {
    return !completed(column) && !!task.due && task.due < new Date().toLocaleDateString('sv-SE', {timeZone:this.api.config?.time_zone});
  }

  private startPress(start: PointerEvent, task: Task, column: Column) {
    this.cancelPress?.();
    if (!start.isPrimary || start.button !== 0 || this.busy) return;
    this.skipTaskClick = false;
    if (this.board?.locked) return;
    const card = start.currentTarget as HTMLButtonElement;
    const controller = new AbortController();
    const options = { signal: controller.signal, capture: true };
    const timer = window.setTimeout(() => card.setAttribute('data-held', ''), 750);
    const moved = (event: PointerEvent) => event.pointerId !== start.pointerId ||
      Math.hypot(event.clientX - start.clientX, event.clientY - start.clientY) > 8;
    const cancel = () => {
      window.clearTimeout(timer);
      controller.abort();
      card.removeAttribute('data-held');
      this.cancelPress = undefined;
      this.requestUpdate();
      this.skipTaskClick = true;
    };
    this.cancelPress = cancel;
    window.addEventListener('pointermove', event => {
      if (moved(event)) cancel();
    }, options);
    window.addEventListener('pointercancel', cancel, options);
    window.addEventListener('pointerdown', cancel, options);
    window.addEventListener('blur', cancel, options);
    this.renderRoot.querySelector('.scroll')?.addEventListener('scroll', cancel, options);
    window.addEventListener('pointerup', event => {
      const held = card.hasAttribute('data-held');
      cancel();
      if (moved(event) || this.busy) return;
      this.skipTaskClick = held;
      if (held) this.deleteItem({kind:'task', item:task, column});
    }, options);
  }

  private card(task: Task, column: Column) {
    const due = new Date(`${task.due}T00:00:00`);
    const steps = task.checklist ?? [];
    const count = steps.filter(step => step.done).length;
    const edit = () => this.editor = {kind:'task' as const, item:task, column};
    const late = this.late(task,column);
    return html`<div class="task-row" ?data-late=${late} data-task=${task.id}>
    <span class="task-grip" ?hidden=${this.board?.locked} title="Drag task">${icon(GripVertical)}</span>
    <button class="task"
      @pointerdown=${(event: PointerEvent) => this.startPress(event, task, column)}
      @contextmenu=${(event: MouseEvent) => { if (this.cancelPress) event.preventDefault(); }}
      @click=${(event: MouseEvent) => {
        if (!event.detail || !this.skipTaskClick) edit();
      }}>
      <span class="schedule"><span class=${`priority ${task.priority}`}>${task.priority}</span>
        ${late ? html`<span class="danger">Overdue</span>` : nothing}
        ${task.files?.length ? html`<span>${icon(Paperclip)} ${task.files.length}</span>` : nothing}
        ${task.comments?.length ? html`<span>${icon(MessageSquare)} ${task.comments.length}</span>` : nothing}
        ${!completed(column) && task.repeat ? html`<span>${icon(Repeat)} ${task.repeat}</span>` : nothing}
        ${!completed(column) && task.reminder ? html`<span>${icon(Bell)} ${task.reminder}</span>` : nothing}</span>
      <strong>${task.name}</strong>${task.description ? html`<span class="description">${task.description}</span>` : nothing}
      ${this.tags(task)}
      ${steps.length ? html`<span class="progress"><progress aria-label="Checklist" max=${steps.length} value=${count}></progress>${count}/${steps.length}</span>` : nothing}
      ${task.due || task.people.length ? html`<footer>${task.due ? html`<time class=${late ? 'danger' : ''} datetime=${task.due}>${icon(CalendarDays)}${due.toLocaleDateString(undefined, {month:'short',day:'numeric',year: due.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined})}</time>` : nothing}
      <span class="faces" title=${task.people.map(key => this.person(key)).join(', ')}>${task.people.slice(0,3).map(key => {
        const picture = this.api.states[key]?.attributes.entity_picture;
        const name = this.person(key);
        return picture ? html`<img alt=${name} src=${picture}>` : html`<span aria-label=${name}>${name.split(' ').map(word => word[0]).join('').slice(0,2)}</span>`;
      })}${task.people.length > 3 ? `+${task.people.length - 3}` : nothing}</span></footer>` : nothing}
    </button>
    ${!this.board?.locked ? html`<div class="task-actions">
      ${completed(column) ? html`<button @click=${() => this.archive(task)}>${icon(Archive)} Archive</button>` :
        html`<button @click=${() => this.complete(task,column)}>${icon(CircleCheck)} Complete</button>`}
      <button title="Edit task" @click=${edit}>${icon(Pencil)}</button>
      <button title="Delete task" class="danger" @click=${() => this.deleteItem({kind:'task', item:task, column})}>${icon(Trash2)}</button>
    </div>` : nothing}</div>`;
  }

  private rows(rows:Row[]) {
    const list = this.view === 'List' || this.view === 'Archive';
    return html`<div class="records">
      ${list && rows.length ? html`<div class="list-head">
        <span>Task</span><span>Column</span><span>Priority</span><span>Due date</span><span>Assigned to</span>
      </div>` : nothing}
      ${rows.length ? rows.map(({task,column}) => html`
      <div class="record" ?data-late=${this.late(task,column)}>
        ${task.archived ? html`<button title="Restore task" aria-label="Restore task" ?disabled=${this.board?.locked} @click=${() => this.archive(task)}>${icon(RotateCcw)}<span>Restore</span></button>` :
        html`<button title=${completed(column) ? 'Completed' : 'Complete task'} ?disabled=${completed(column) || this.board?.locked} @click=${() => this.complete(task,column)}>${icon(CircleCheck)}</button>`}
        <button class="summary" @click=${() => this.editor = {kind:'task',item:task,column}}>
          ${list ? html`
            <span class="list-title"><strong>${task.name}</strong>${this.tags(task)}</span>
            <span>${column.name}</span>
            <span class=${`priority ${task.priority}`}>${task.priority}</span>
            <span class="list-due">${task.due || 'No date'}</span>
            <span>${task.people.map(key => this.person(key)).join(', ') || 'Unassigned'}</span>` :
          html`<strong>${task.name}</strong>${this.tags(task)}
            <span class="details">${[column.name, task.priority, task.due, ...task.people.map(key => this.person(key))].filter(Boolean).join(' / ')}</span>`}
        </button>
      </div>`) : html`<p>No matching tasks</p>`}</div>`;
  }

  private calendar(rows:Row[], column?:Column) {
    const selected = new Date(`${this.day}T12:00:00`);
    const year = selected.getFullYear();
    const month = selected.getMonth();
    const start = new Date(year,month,1);
    const total = new Date(year,month+1,0).getDate();
    const byDate = new Map<string,Row[]>();
    for (const row of rows) {
      const key = row.task.due;
      if (!byDate.has(key)) byDate.set(key, []);
      byDate.get(key)!.push(row);
    }
    const shift = (offset:number) => this.day = dateKey(new Date(year,month+offset,1));
    return html`<div class="month"><header>
      <button title="Previous month" @click=${() => shift(-1)}>${icon(ChevronLeft)}</button>
      <h3>${start.toLocaleDateString(undefined,{month:'long',year:'numeric'})}</h3>
      <button title="Next month" @click=${() => shift(1)}>${icon(ChevronRight)}</button>
      <button @click=${() => this.day = dateKey(new Date())}>Today</button></header>
      <div class="days">${['Mo','Tu','We','Th','Fr','Sa','Su'].map(name => html`<span>${name}</span>`)}
      ${Array.from({length:(start.getDay()+6)%7}, () => html`<span></span>`)}
      ${Array.from({length:total}, (_,index) => {
        const key = dateKey(new Date(year,month,index+1));
        const entries = byDate.get(key) ?? [];
        return html`<button aria-label=${`${key}: ${entries.length} tasks`} aria-pressed=${key === this.day} title=${entries.map(row => row.task.name).join(', ')} @click=${() => this.day = key}>
          ${index+1}${entries.length ? html`<span>${entries.length}</span>` : nothing}</button>`;
      })}</div>
      <header><h3>${selected.toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'})}</h3>
        <button ?disabled=${!column || this.board?.locked} @click=${() => this.editor = {kind:'task',column,due:this.day}}>${icon(Plus)} Add task</button></header>
      ${this.rows(byDate.get(this.day) ?? [])}
      ${byDate.has('') ? html`<details><summary>No due date (${byDate.get('')!.length})</summary>${this.rows(byDate.get('')!)}</details>` : nothing}</div>`;
  }

  private alternate(board:Board) {
    if (this.view === 'Activity') {
      const entries = this.snapshot?.activity?.filter(entry => entry.board === board.id) ?? [];
      return html`<div class="task-list activity">
        <header>${icon(History)}<h3>${entries.length} ${entries.length === 1 ? 'change' : 'changes'}</h3></header>
        ${entries.length ? html`<div class="list-head">
          <span>Task</span><span>Changed by</span><span>Action</span><span>Column</span><span>Date and time</span>
        </div>
        ${entries.map(entry => html`<div class="record">
          <strong>${entry.name}</strong><span>${entry.actor}</span><span>${entry.action}</span><span>${entry.column}</span>
          <time datetime=${entry.at}>${new Date(entry.at).toLocaleString()}</time>
        </div>`)}` : html`<p>No activity yet</p>`}
      </div>`;
    }
    const rows = board.columns.flatMap(column => column.tasks.filter(task => !!task.archived === (this.view === 'Archive') &&
      (!this.hideDone || this.view === 'Archive' || !completed(column)) &&
      (!this.filter || task.people.includes(this.filter))).map(task => ({column,task})));
    const archived = this.view === 'Archive';
    const column = board.columns.find(current => !completed(current)) ?? board.columns[0];
    if (this.view === 'Calendar') return this.calendar(rows, column);
    return html`<div class=${archived ? 'task-list archive' : 'task-list'}>
      <header><h3>${rows.length} ${archived ? 'archived ' : ''}${rows.length === 1 ? 'task' : 'tasks'}</h3>
        ${archived ? html`<button class="primary" ?disabled=${board.locked || !board.columns.some(c => completed(c) && c.tasks.some(t => !t.archived))}
          @click=${() => this.archive()}>${icon(Archive)} Archive all completed tasks</button>` :
          html`<button class="primary" ?disabled=${!column || board.locked} @click=${() => this.editor = {kind:'task',column}}>${icon(Plus)} Add task</button>`}
      </header>
      ${this.rows(archived ? rows : rows.sort((left,right) => (left.task.due || 'z').localeCompare(right.task.due || 'z')))}
    </div>`;
  }

  private toggleColumn(key:string) {
    const next = new Set(this.collapsed);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    this.collapsed = next;
  }

  private wallpaperLoaded(event:Event) {
    const image = event.target as HTMLImageElement;
    image.hidden = false;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d');
    if (!context) return;
    try {
      context.drawImage(image, 0, 0, 1, 1);
      const [r,g,b] = context.getImageData(0,0,1,1).data;
      image.dataset.tone = 0.2126*r + 0.7152*g + 0.0722*b < 128 ? 'dark' : 'light';
    } catch (error) {
      // Cross-origin images cannot be sampled; keep opaque theme surfaces.
      if (!(error instanceof DOMException && error.name === 'SecurityError')) throw error;
      delete image.dataset.tone;
    }
  }

  render() {
    const board = this.board;
    const mine = this.api && this.myPerson;
    const people = this.api ? Object.keys(this.api.states).filter(key => key.startsWith('person.') && key !== mine) : [];
    return html`<main class=${board?.color ?? 'neutral'}>
      ${board?.background ? html`<img class="wallpaper" alt="" referrerpolicy="no-referrer" src=${board.background}
        style=${`opacity:${(board.opacity ?? 25)/100};filter:blur(${board.blur ?? 0}px)`}
        @error=${(event:Event) => (event.target as HTMLImageElement).hidden = true} @load=${this.wallpaperLoaded}>` : nothing}
      <header class="bar">
        ${this.narrow ? html`<button title="Menu" @click=${() => this.dispatchEvent(new CustomEvent('hass-toggle-menu', {bubbles:true, composed:true}))}>${icon(Menu)}</button>` : nothing}
        <b>${icon(Columns3)} SmartBoard Home</b>
        <button title="Refresh boards" ?disabled=${this.busy} @click=${() => this.refresh()}>${icon(RefreshCw)}</button>
        <button ?disabled=${!this.snapshot || this.busy} @click=${() => this.editor = {kind:'board'}}>${icon(Plus)} New board</button>
      </header>
      ${!this.editor ? this.notice() : nothing}
      ${board ? html`<div class="tools" ?inert=${this.busy}>
        <label class="switch">${icon(symbols[board.icon ?? 'board'])}<strong>${board.name}</strong>${icon(ChevronDown)}<select aria-label="Board" @change=${(event: Event) => this.selected = (event.target as HTMLSelectElement).value}>${this.snapshot!.boards.map(current => html`<option value=${current.id} ?selected=${current === board}>${current.name}</option>`)}</select></label>
        <button title=${board.locked ? 'Unlock board' : 'Lock board'} @click=${() => {
          if (board.locked && !confirm(`Unlock "${board.name}" for everyone?`)) return;
          void this.save((_, current) => current.locked = !current.locked);
        }}>${icon(board.locked ? Lock : LockOpen)}${board.locked ? 'Locked' : ''}</button>
        <button title="Edit board" ?hidden=${board.locked} @click=${() => this.editor = {kind:'board', item:board}}>${icon(Pencil)}</button>
        <button class="primary" ?hidden=${board.locked} @click=${() => this.editor = {kind:'column'}}>${icon(Plus)} Add column</button>
      </div>
      <div class="filters" ?inert=${this.busy}><nav aria-label="Views">${Object.entries(views).map(([name,symbol]) => html`
        <button title=${name} aria-label=${name} aria-pressed=${this.view === name} @click=${() => this.view = name}>${icon(symbol)}<span>${name}</span></button>`)}</nav>
      ${this.view !== 'Archive' && this.view !== 'Activity' ? html`<button aria-pressed=${this.hideDone} @click=${() => this.hideDone = !this.hideDone}>
        ${icon(this.hideDone ? ChevronRight : ChevronDown)}${this.hideDone ? 'Show done' : 'Hide done'}</button>` : nothing}
      <select ?hidden=${this.view === 'Activity'} aria-label="Filter by person" @change=${(event: Event) => this.filter = (event.target as HTMLSelectElement).value}>
        <option value="" ?selected=${!this.filter}>All tasks</option>
        <option value=${mine ?? 'unlinked'} ?disabled=${!mine} ?selected=${!!mine && this.filter === mine}>My tasks</option>
        ${people.map(key => html`<option value=${key} ?selected=${this.filter === key}>${this.person(key)}</option>`)}
      </select></div>
      <div class="scroll" ?inert=${this.busy}>${this.view !== 'Board' ? this.alternate(board) : keyed(`${board.id}:${this.snapshot!.revision}:${this.redraw}:${this.filter}`, html`<div class="lanes">
        ${board.columns.map((column,index) => {
          const visible = column.tasks.filter(task => !task.archived && (!this.filter || task.people.includes(this.filter)));
          const folded = this.collapsed.has(column.id) || (this.hideDone && completed(column));
          return html`<section><header class=${column.color ?? ''}><span class="grip" ?hidden=${board.locked} title="Drag column">${icon(GripVertical)}</span>${column.icon ? icon(symbols[column.icon]) : completed(column) ? icon(CircleCheck) : html`<i></i>`}<h3>${column.name}</h3><small>${visible.length}</small>
          <span class="page">${index+1}/${board.columns.length}</span>
          <button aria-expanded=${!folded} title=${`${folded ? 'Expand' : 'Collapse'} ${column.name}`} @click=${() => {
            if (completed(column) && this.hideDone) {
              this.hideDone = false;
              if (!this.collapsed.has(column.id)) return;
            }
            this.toggleColumn(column.id);
          }}>${icon(folded ? ChevronRight : ChevronDown)}</button>
          <button title="Edit column" ?hidden=${board.locked} @click=${() => this.editor = {kind:'column', item:column}}>${icon(Pencil)}</button></header>
          <div class="tasks" ?hidden=${folded} data-id=${column.id}>${visible.map(task => this.card(task, column))}</div>
          <button class="add" ?hidden=${folded || board.locked} @click=${() => this.editor = {kind:'task', column}}>${icon(Plus)} Add task</button>
        </section>`; })}</div>`)}</div>` : html`<p>${this.snapshot ? 'No boards yet' : this.error ? '' : 'Loading boards...'}</p>`}
      ${this.editor ? this.dialog(this.editor) : nothing}
    </main>`;
  }
}

if (!customElements.get('kanban-home')) customElements.define('kanban-home', KanbanHome);

type CardOptions = { board?: string; person?: string; overdue_only?: boolean; title?: string };

class KanbanTasksCard extends LitElement {
  static properties = { options: {state:true}, snapshot: {state:true}, failed: {state:true} };
  static styles = css`
    ha-card { display:block; padding:16px; overflow-wrap:anywhere }
    h2 { margin:0 0 8px; font-size:18px }
    a { display:flex; align-items:center; gap:10px; min-height:44px; padding:6px 0; text-decoration:none; color:inherit; border-top:1px solid var(--divider-color,#ddd) }
    small { display:block; color:var(--secondary-text-color) }
    time { margin-left:auto; white-space:nowrap; font-size:13px }
    .late { color:var(--error-color,#b83248) }
  `;
  private options: CardOptions = {};
  private snapshot?: Snapshot;
  private failed = false;
  private api?: Hass;
  private stopWatching?: () => void;
  private queued = false;
  private loading = false;

  setConfig(options: CardOptions) { this.options = options; }
  set hass(value: Hass) {
    const first = !this.api || this.api.connection !== value.connection;
    this.api = value;
    if (first && this.isConnected) this.watch();
  }
  private watch() {
    this.stopWatching?.();
    this.stopWatching = watchBoards(this.api!, () => this.refresh());
    void this.refresh();
  }
  connectedCallback() {
    super.connectedCallback();
    if (this.api) this.watch();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    this.stopWatching?.();
  }
  private async refresh() {
    if (!this.api) return;
    if (this.loading) { this.queued = true; return; }
    this.loading = true;
    try {
      this.snapshot = await this.api.callApi('GET', endpoint);
      this.failed = false;
    } catch { this.failed = true; }
    finally {
      this.loading = false;
      if (this.queued && this.isConnected) { this.queued = false; void this.refresh(); }
    }
  }
  render() {
    const options = this.options;
    const today = new Date().toLocaleDateString('sv-SE', {timeZone:this.api?.config?.time_zone});
    const tasks = (this.snapshot?.boards ?? [])
      .filter(board => !options.board || board.id === options.board || board.name === options.board)
      .flatMap(board => board.columns.filter(column => !completed(column)).flatMap(column =>
        column.tasks.map(task => ({board, column, task, late: !!task.due && task.due < today}))))
      .filter(row => (!options.person || row.task.people.includes(options.person)) && (!options.overdue_only || row.late))
      .sort((left, right) => (left.task.due || 'z').localeCompare(right.task.due || 'z'));
    return html`<ha-card><h2>${options.title ?? (options.overdue_only ? 'Overdue tasks' : 'Open tasks')}</h2>
      ${this.failed ? 'Unable to load tasks' : !this.snapshot ? 'Loading...' : !tasks.length ? 'No matching tasks' : tasks.map(({board,column,task,late}) => html`
        <a href=${`/kanban-home?board=${encodeURIComponent(board.id)}`}><span>${task.name}<small>${board.name} / ${column.name}</small></span>
        ${task.due ? html`<time class=${late ? 'late' : ''}>${task.due}</time>` : nothing}</a>`)}</ha-card>`;
  }
}

if (!customElements.get('kanban-tasks-card')) customElements.define('kanban-tasks-card', KanbanTasksCard);