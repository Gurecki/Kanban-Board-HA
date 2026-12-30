import { css } from 'lit';

export const styles = css`
  :host { display:block; height:100vh; height:100dvh; max-height:100%; font: 15px/1.4 'Segoe UI', sans-serif; color:var(--primary-text-color,#192f36); --paper:var(--card-background-color, #fff); --muted:var(--secondary-text-color,#546771); --line:var(--divider-color,#dce4e6); }
  * { box-sizing:border-box; letter-spacing:0 }
  .mint { --accent:#21a968 } .violet { --accent:#9160ca } .coral { --accent:#ea7349 } .sky { --accent:#269fc3 } .lime { --accent:#86ad25 }
  main { position:relative; isolation:isolate; overflow:hidden }
  .appearance { display:contents }
  .preview { height:120px; overflow:hidden; border-radius:8px; background:color-mix(in srgb,var(--accent) 8%,var(--primary-background-color,#f8fafb)) }
  .preview img { width:100%; height:100%; object-fit:cover }
  .preview img:not([src]) { display:none }
  .file { display:flex; align-items:center; justify-content:space-between }
  .photo { width:100%; max-height:45dvh; object-fit:contain }
  .file button,.comment { overflow-wrap:anywhere; min-width:0; text-align:left }
  .comment { white-space:pre-wrap; padding:8px 0; border-bottom:1px solid var(--line) }
  .file label { flex:none }
  .wallpaper { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:.25; z-index:-1; pointer-events:none }
  .switch svg:first-child { width:24px; height:24px }
  .symbol { position:relative; display:inline-grid; place-items:center; width:44px; height:44px; cursor:pointer }
  .symbol input[type=radio] { position:absolute; inset:3px; width:38px; height:38px; margin:0; background:none; border-radius:6px }
  .symbol svg { pointer-events:none }
  .symbol:has(:checked) { color:var(--accent) }
  .tags { display:flex; gap:6px; flex-wrap:wrap; max-width:100% }
  .tags .tag { display:inline-flex; align-items:center; overflow-wrap:anywhere; max-width:100%; border-radius:5px; padding:3px 8px; font-size:12px; background:color-mix(in srgb,var(--accent) 17%,var(--paper)); border-left:4px solid var(--accent) }
  .tags button[aria-pressed=true] { box-shadow:inset 0 0 0 2px var(--accent) }
  .step select { width:40%; flex:none }
  form footer { flex-wrap:wrap }
  .teal { --accent:#168b80 } .blue { --accent:#4678dc } .rose { --accent:#db657b } .gold { --accent:#dd951c } .neutral { --accent:#85909b }
  main { height:100%; display:flex; flex-direction:column; background:color-mix(in srgb,var(--accent) 8%,var(--primary-background-color,#f8fafb)); --pad:clamp(14px,3%,48px) }
  header,footer,.tools,.faces,time,b,.switch,button { display:flex; align-items:center; gap:8px }
  .bar { padding:10px var(--pad); background:var(--paper); border-bottom:1px solid var(--line) }
  b { margin-right:auto; font-size:17px } b svg { color:#159386; width:24px; height:24px }
  svg { width:17px; height:17px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; flex:none }
  button,input,select,textarea { color:inherit; font:inherit; border-radius:6px }
  button { border:0; background:none; cursor:pointer; justify-content:center; font-size:14px; font-weight:600; min-height:38px; padding:8px 10px }
  button:hover { background:color-mix(in srgb,currentColor 7%,transparent) } button:disabled { opacity:.55; cursor:wait }
  .primary { background:#08766d; color:white; padding:10px 16px; margin-left:auto; flex:none } .primary:hover { background:#065e57 }
  .tools { padding:24px var(--pad) 18px }
  main:has(.wallpaper) :is(.tools,.filters,section header[class=""],.add,[role=alert]) { background:var(--paper) }
  main:has(.wallpaper) .filters { margin-bottom:10px }
  .wallpaper[data-tone=dark]:not([hidden]) ~ .tools { background:#101820d9; color:white }
  .wallpaper[data-tone=light]:not([hidden]) ~ .tools { background:#ffffffd9; color:#111 }
  .switch select { color:var(--primary-text-color,#192f36) }
  .page { display:none; font-size:12px }
  section header { padding:4px 8px; border-radius:8px }
  main section header[class]:not([class=""]) { background:var(--accent); color:black; color:contrast-color(var(--accent)) }
  section header:is(.blue,.violet) { --header-text:white }
  @supports not (color:contrast-color(red)) {
    main section header[class]:not([class=""]) { color:var(--header-text,black) }
  }
  section header[class]:not([class=""]) .grip { color:inherit }
  section header[class]:not([class=""]) small { background:transparent }
  [hidden] { display:none !important }
  .filters { padding:0 var(--pad) 14px; display:flex; align-items:center; gap:8px; flex-wrap:wrap }
  .filters select { width:min(200px,100%); flex:1; max-width:200px; margin:0; min-height:44px }
  nav { display:flex; border:1px solid var(--line); background:var(--paper); border-radius:7px; padding:2px }
  nav button[aria-pressed=true],.days button[aria-pressed=true] { color:white; background:#08766d }
  .records,.month { max-width:960px; margin:auto; background:var(--paper); border-radius:6px; overflow-wrap:anywhere }
  .record { display:flex; align-items:center; padding:8px; gap:6px; border-bottom:1px solid var(--line) }
  .record .summary { flex:1; flex-wrap:wrap; min-width:0; text-align:left; justify-content:flex-start }
  .summary .details,.record time { width:100%; font-size:13px; font-weight:400; color:var(--muted) }
  .task-list { background:var(--paper); border:1px solid var(--line); border-radius:10px; overflow-wrap:anywhere }
  .task-list header { padding:12px 16px; border-bottom:1px solid var(--line); flex-wrap:wrap }
  .task-list header button { max-width:100% }
  .task-list .records { max-width:none }
  .task-list .record:last-child { border-bottom:0 }
  .task-list .record > button:first-child { flex:0 0 var(--action-width,44px) }
  .task-list .record[data-late] { border-left:0; box-shadow:inset 4px 0 var(--error-color,#bd3144) }
  .task-list [data-late] .list-due { color:var(--error-color,#bd3144); font-weight:600 }
  .task-list .summary { font-weight:400; min-height:44px }
  .list-title { display:flex; align-items:center; flex-wrap:wrap; gap:8px; min-width:0 }
  .list-title strong { min-width:0 }
  .list-head { display:none }
  @container (min-width:900px) {
    .archive { --action-width:108px }
    .list-head,.task-list .summary,.activity .record { display:grid; grid-template-columns:2fr 1fr .75fr .85fr 1.2fr; gap:20px; justify-items:start; align-items:center }
    .list-head { margin-inline:calc(var(--action-width,44px) + 14px) 8px; padding:10px; color:var(--muted); font-size:13px; font-weight:600 }
    .activity .list-head,.activity .record { margin:0; padding:14px 16px; grid-template-columns:2fr 1fr .8fr 1fr 1.4fr }
    .list-head + .record { border-top:1px solid var(--line) }
  }
  @container (width < 900px) {
    .archive .record > button:first-child span { display:none }
    .activity .record { flex-wrap:wrap; padding:12px 16px; font-size:14px }
    .activity .record strong { width:100% }
    .activity .record span:last-of-type::before { content:'· '; color:var(--muted) }
    .task-list .list-title { width:100%; font-size:14px; color:var(--primary-text-color,#192f36) }
    .task-list .summary { font-size:13px; color:var(--muted) }
  }
  .record button:disabled { color:#08766d; cursor:default }
  .month header { padding:6px; justify-content:space-between; flex-wrap:wrap; gap:2px }
  .days { display:grid; grid-template-columns:repeat(7,minmax(0,1fr)); text-align:center; font-size:13px; color:var(--muted) }
  .days button { min-width:0; min-height:56px; padding:3px; flex-direction:column; gap:2px; border:1px solid var(--line); border-radius:0 }
  .days button span { background:#fae3ad; color:#714210; padding:0 5px; border-radius:5px; font-size:12px }
  summary { padding:12px; cursor:pointer }
  details a { color:var(--primary-color,#08766d); display:inline-block; padding:10px }
  details .step select { flex:1 }
  .step,.progress { display:flex; align-items:center; gap:8px }
  .step input[type=checkbox] { flex:none }
  .progress { width:100%; font-size:13px; color:var(--muted) }
  progress { flex:1; min-width:0; height:8px; accent-color:#08766d }
  .switch { position:relative; min-width:0; font-size:26px } .switch strong { white-space:nowrap; overflow:hidden; text-overflow:ellipsis }
  .switch select { position:absolute; inset:0; width:100%; opacity:0; cursor:pointer } .switch:focus-within { outline:2px solid var(--accent) }
  .scroll { overflow-y:auto; overflow-x:hidden; flex:1; padding:0 var(--pad) 24px }
  .lanes { display:flex; flex-wrap:wrap; align-content:flex-start; align-items:flex-start; gap:20px; min-height:100% }
  section { flex:1 0 min(290px,85%); max-width:470px; min-width:0; --dot:#67809c }
  section:nth-child(3n+2) { --dot:#d69221 } section:nth-child(3n) { --dot:#199779 }
  section header { margin-bottom:8px } .grip { display:flex; cursor:grab; touch-action:none; color:var(--muted) }
  i { background:var(--dot); width:10px; height:10px; border-radius:50%; flex:none }
  h3,h2,p { margin:0; overflow-wrap:anywhere } h3 { font-size:16px } small { margin-right:auto; padding:1px 7px; border-radius:5px; background:color-mix(in srgb,var(--dot) 16%,transparent) }
  .tasks { min-height:50px; display:grid; gap:12px; grid-template-columns:minmax(0,1fr) }
  .tasks:not(:has(.task)) { border:1px dashed var(--muted); border-radius:6px; opacity:.5 }
  .task { width:100%; flex-direction:column; align-items:flex-start; text-align:left; background:var(--paper); border:1px solid var(--line); padding:16px; border-radius:8px; box-shadow:0 2px 3px #15373909; overflow-wrap:anywhere; cursor:grab; animation:appear .16s ease-out }
  .task:hover { background:var(--paper); border-color:var(--accent) } .sortable-ghost { opacity:.35 }
  .task { position:relative; user-select:none; -webkit-user-select:none; -webkit-touch-callout:none; touch-action:pan-x pan-y pinch-zoom }
  .task-row { min-width:0 }
  .task-actions { display:flex; justify-content:flex-end; background:var(--paper); border-radius:0 0 8px 8px }
  .task-row:has(.task-actions) .task { border-radius:8px 8px 0 0 }
  .task-actions button:first-child { margin-right:auto }
  [data-late] { border-left:4px solid var(--error-color,#bd3144); border-radius:8px }
  .task[data-held]::after { content:'Release to delete'; position:absolute; inset:0; display:grid; place-items:center; background:#99263b; color:white; border-radius:inherit; pointer-events:none }
  .task strong { font-size:16px } .description { font-weight:400; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden }
  .description,time,.add,section button:not(.task) { color:var(--muted) }
  .schedule,.schedule span { display:flex; align-items:center; gap:5px }
  .schedule { flex-wrap:wrap; gap:10px; color:var(--muted); font-size:12px }
  .schedule svg { width:14px; height:14px }
  .priority { font-size:12px; padding:2px 8px; border-radius:4px } .Low { color:#245aa3; background:#e5efff } .Medium { color:#864c06; background:#fff0cf } .High { color:#aa3042; background:#ffe6eb }
  footer { width:100%; margin-top:6px; font-size:13px } .faces { margin-left:auto; gap:0 }
  .faces>* { border-radius:50%; border:2px solid var(--paper); width:31px; height:31px; object-fit:cover; margin-left:-5px; display:grid; place-items:center; background:#caebe7; color:#115a55; font-size:11px } .faces>*:nth-child(even) { background:#f7d9c0; color:#793f22 }
  .add { margin-top:8px; width:100%; justify-content:flex-start }
  dialog { background:var(--paper); color:inherit; padding:0; border:1px solid var(--line); border-radius:8px; width:min(460px,94%); max-height:92dvh; box-shadow:0 16px 70px #0002 }
  dialog::backdrop { background:#0e202962 } form { display:grid; padding:22px; gap:14px; grid-template-columns:minmax(0,1fr) } h2 { margin-right:auto; font-size:21px }
  label,legend { font-weight:600; font-size:14px } input,textarea,select { display:block; background:var(--paper); border:1px solid var(--line); width:100%; padding:9px; margin-top:4px; font-weight:400; font-size:16px; min-width:0 }
  textarea { resize:vertical } .pair { display:grid; grid-template-columns:1fr 1.25fr; gap:12px } .pair label { min-width:0 }
  fieldset { border:0; margin:0; padding:0; min-width:0 } .person { display:inline-flex; gap:6px; padding:6px 12px 0 0; align-items:center; overflow-wrap:anywhere }
  input[type=checkbox] { width:18px; height:18px; accent-color:#08766d; margin:0 }
  input[type=radio] { appearance:none; display:inline-block; background:var(--accent); width:30px; height:30px; border-radius:50%; margin:10px 12px 0 3px; cursor:pointer } input:checked { outline:2px solid currentColor; outline-offset:2px }
  .danger,[role=alert] { color:var(--error-color,#bd3144) } [role=alert],p { padding:12px var(--pad) }
  @keyframes appear { from { opacity:.5; transform:translateY(3px) } }
  :host { container-type:inline-size; min-width:0; min-height:0 }
  .task-grip { display:none }
  @media (any-pointer:coarse) {
    .task-row { position:relative }
    .task-grip { position:absolute; top:0; right:0; z-index:1; display:grid; place-items:center; width:44px; height:44px; touch-action:none; color:var(--muted); cursor:grab }
    .task { cursor:pointer }
    .task .schedule { padding-right:32px }
  }
  @container (max-width:640px) {
    nav button span { display:none }
    .filters select { padding:5px; font-size:14px; flex-basis:110px }
    .filters { gap:5px }
    nav button { padding:4px; gap:0 }
    .switch svg:first-child { width:17px; height:17px }
    main { --pad:12px }
    .bar,.tools { gap:2px }
    .bar { padding:5px 8px }
    b { font-size:15px; white-space:nowrap }
    b svg { display:none }
    button,.grip,.switch,.person { min-height:44px }
    button,.grip { min-width:44px; padding:8px; flex-shrink:0 }
    .grip { justify-content:center; margin-left:-12px }
    .tools { padding-block:8px }
    .switch { font-size:20px; gap:4px }
    .primary { padding-inline:12px }
    .scroll { padding-bottom:calc(24px + env(safe-area-inset-bottom)); overscroll-behavior-y:contain }
    .scroll:has(.lanes) { padding:0; min-height:0; overflow:hidden }
    .lanes { flex-flow:row nowrap; align-items:stretch; height:100%; gap:0; overflow-x:auto; scroll-snap-type:x mandatory; overscroll-behavior-x:contain }
    section { flex:0 0 100%; max-width:none; overflow-y:auto; scroll-snap-align:start; scroll-snap-stop:always; padding:0 var(--pad) calc(24px + env(safe-area-inset-bottom)) }
    .page { display:inline }
    section header { margin-bottom:4px; gap:6px }
    section header button { margin-right:-8px }
    .tasks { gap:10px }
    .task { padding:13px; gap:6px }
    .task footer { flex-wrap:wrap; margin-top:2px }
    .add { margin-top:4px }
    form { padding:15px; gap:10px }
    .person { padding:0 12px 0 0 }
    input[type=checkbox] { flex:none; width:20px; height:20px }
    dialog { max-height:calc(100dvh - 24px); overscroll-behavior:contain }
  }
  @container (max-width:380px) {
    .pair { grid-template-columns:minmax(0,1fr) }
    .bar button:last-child,.tools .primary { padding-inline:6px; gap:4px; font-size:13px }
    .bar { flex-wrap:wrap }
    .switch { font-size:18px }
  }
  @media(prefers-reduced-motion:reduce) { .task { animation:none } }
`;