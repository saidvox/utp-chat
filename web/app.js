const $ = (id) => document.getElementById(id);
const state = {view: "student", student: null, staff: null, cases: [], busy: false, pendingChat: false, conversation: [], topic: ""};
const code = (id) => "CC-" + String(id).padStart(4, "0");
const authors = {student: "Estudiante", system: "UTP+Chat", advisor: "Asesor"};
let lookupRevision = 0;
let staffRevision = 0;

function el(type, text, className) {
  const node = document.createElement(type);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function notice(id, text, error = false) {
  $(id).textContent = text;
  $(id).classList.toggle("error", error);
}

async function api(url, data) {
  const settings = data === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  };
  const response = await fetch(url, settings);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "La solicitud no se completó.");
  return result;
}

function badge(value) {
  const style = value === "Alta" ? "tag emphasis" : value === "Resuelto" ? "tag closed" : "tag";
  return el("span", value, style);
}

function renderThread(target, messages) {
  const container = $(target);
  const nodes = messages.map((message) => {
    const item = el("div", "", "bubble " + message.role);
    item.append(el("strong", authors[message.role]), el("p", message.body));
    if (message.decision) item.append(el("p", message.decision, "decision"));
    if (message.links) {
      const sources = el("div", "", "sources");
      sources.append(el("span", message.origin, "origin"));
      for (const reference of message.links) {
        const link = el("a", reference.label);
        link.href = reference.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        sources.append(link);
      }
      item.append(sources);
    }
    return item;
  });
  if (target === "student-thread" && state.pendingChat) {
    const pending = el("div", "Revisando la consulta…", "bubble system pending");
    pending.setAttribute("role", "status");
    nodes.push(pending);
  }
  container.replaceChildren(...nodes);
  container.scrollTop = container.scrollHeight;
}

function renderStudent(item) {
  state.student = item;
  $("case-panel").hidden = !item;
  const started = !!item || state.conversation.length > 0;
  $("chat-intro").hidden = started;
  $("active-title").hidden = !started;
  $("student-thread").hidden = !started;
  $("prompt-examples").hidden = started;
  $("create-ticket").hidden = Boolean(item) || state.conversation.at(-1)?.canEscalate !== true;
  $("case-caption").textContent = item ? item.state : "";
  $("student-form").hidden = item?.state === "Resuelto";
  $("student-message").minLength = item ? 8 : 2;
  $("student-message").placeholder = item ? "Agrega un mensaje al ticket…" : "Escribe tu pregunta…";
  if (!item) {
    renderThread("student-thread", state.conversation);
    return;
  }
  $("student-code").textContent = code(item.id);
  $("lookup-code").value = code(item.id);
  const data = [["Estado", item.state], ["Área", item.area], ["Prioridad", item.priority]];
  $("student-summary").replaceChildren(...data.flatMap(([label, value]) => {
    const term = el("dt", label);
    const detail = el("dd");
    detail.append(label === "Área" ? document.createTextNode(value) : badge(value));
    return [term, detail];
  }));
  renderThread("student-thread", item.messages);
}

function renderQueue() {
  const filter = $("state-filter").value;
  const rows = state.cases.filter((item) => !filter || item.state === filter);
  $("case-count").textContent = rows.length + (rows.length === 1 ? " caso" : " casos");
  const elements = rows.map((item) => {
    const entry = el("button", "", "case-row");
    entry.type = "button";
    entry.dataset.id = String(item.id);
    if (item.id === state.staff?.id) entry.setAttribute("aria-current", "true");
    const top = el("span", "", "case-top");
    top.append(el("strong", code(item.id)), badge(item.priority));
    const bottom = el("span", "", "case-bottom");
    bottom.append(el("span", item.category), badge(item.state));
    entry.append(top, bottom);
    return entry;
  });
  $("queue-list").replaceChildren(...(elements.length ? elements : [el("p", "Sin casos para este filtro.", "empty")]));
}

async function loadQueue() {
  const data = await api("/api/cases");
  state.cases = data.cases;
  renderQueue();
}

function renderStaff(item) {
  state.staff = item;
  $("detail-heading").textContent = code(item.id);
  $("staff-meta").textContent = item.category + " · " + item.area;
  $("staff-state").replaceChildren(badge(item.state));
  $("staff-content").hidden = false;
  renderThread("staff-thread", item.messages);
  $("take-case").hidden = item.state !== "Recibido";
  $("reply-form").hidden = item.state !== "En atención";
  $("staff-reply").value = "";
  $("draft-origin").textContent = "";
  $("draft-step").textContent = "";
  renderQueue();
}

async function openCase(id) {
  const requestId = ++staffRevision;
  try {
    const item = await api("/api/cases/" + id);
    if (requestId !== staffRevision) return;
    renderStaff(item);
    notice("staff-feedback", "");
  } catch (error) {
    if (requestId === staffRevision) notice("staff-feedback", error.message, true);
  }
}

async function show(view) {
  state.view = view;
  $("student-view").hidden = view !== "student";
  $("staff-view").hidden = view !== "staff";
  for (const tab of ["student", "staff"]) {
    if (view === tab) $("tab-" + tab).setAttribute("aria-current", "page");
    else $("tab-" + tab).removeAttribute("aria-current");
  }
  if (view === "staff") {
    try {
      await loadQueue();
      if (state.view === "staff") {
        const id = state.student?.id || state.staff?.id;
        if (id) await openCase(id);
      }
    } catch (error) {
      notice("staff-feedback", error.message, true);
    }
  } else if (state.student) {
    refreshStudent();
  }
}

async function refreshStudent() {
  const current = state.student;
  if (!current || state.view !== "student" || state.busy) return;
  try {
    const next = await api("/api/cases/" + current.id);
    if (state.student !== current || state.view !== "student" || state.busy) return;
    if (next.messages.length !== current.messages.length || next.state !== current.state) {
      renderStudent(next);
      if (next.state === "Resuelto" && current.state !== "Resuelto") {
        notice("student-status", "El asesor publicó una respuesta.");
      }
    }
  } catch {
    // La próxima consulta automática reintenta sin interrumpir la escritura.
  }
}

$("tab-student").addEventListener("click", () => show("student"));
$("tab-staff").addEventListener("click", () => show("staff"));
$("state-filter").addEventListener("change", renderQueue);
$("queue-list").addEventListener("click", (event) => {
  const row = event.target.closest(".case-row");
  if (row) openCase(Number(row.dataset.id));
});

$("student-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.busy) return;
  const input = $("student-message");
  const message = input.value.trim();
  const existing = state.student;
  const uri = existing ? "/api/cases/" + existing.id + "/follow-up" : "/api/chat";
  const revision = ++lookupRevision;
  state.busy = true;
  $("student-send").disabled = true;
  $("create-ticket").disabled = true;
  if (!existing) {
    state.conversation.push({role:"student", body:message});
    state.pendingChat = true;
    renderStudent(null);
  }
  notice("student-status", existing ? "Guardando…" : "");
  try {
    const item = await api(uri, {message, topic: state.topic});
    if (lookupRevision !== revision) return;
    state.pendingChat = false;
    input.value = "";
    if (existing) {
      renderStudent(item);
      notice("student-status", "Mensaje agregado.");
    } else {
      state.topic = item.topic;
      const studentTurn = state.conversation.at(-1);
      studentTurn.canEscalate = item.can_escalate === true;
      if (item.reason === "datos_sensibles") {
        studentTurn.body = "Mensaje ocultado porque contenía datos sensibles.";
      }
      state.conversation.push({
        role: "system", body: item.answer, links: item.links, origin: item.origen,
        decision: item.decision, canEscalate: item.can_escalate === true,
      });
      renderStudent(null);
      notice("student-status", "");
    }
  } catch (error) {
    if (revision === lookupRevision) {
      state.pendingChat = false;
      if (!existing) {
        state.conversation.pop();
        renderStudent(null);
      }
      notice("student-status", error.message, true);
    }
  } finally {
    $("student-send").disabled = false;
    $("create-ticket").disabled = false;
    state.busy = false;
  }
});

$("create-ticket").addEventListener("click", async () => {
  if (state.busy || state.student || state.conversation.at(-1)?.canEscalate !== true) return;
  const message = state.conversation.filter((m) => m.role === "student" && m.canEscalate)
    .map((m) => m.body).join("\n").slice(0, 1200);
  const revision = ++lookupRevision;
  state.busy = true;
  $("create-ticket").disabled = true;
  $("student-send").disabled = true;
  notice("student-status", "Creando ticket…");
  try {
    const item = await api("/api/cases", {message});
    if (revision !== lookupRevision) return;
    renderStudent(item);
    notice("student-status", "Ticket registrado. Guarda el código " + code(item.id) + ".");
  } catch (error) {
    if (revision === lookupRevision) notice("student-status", error.message, true);
  } finally {
    $("create-ticket").disabled = false;
    $("student-send").disabled = false;
    state.busy = false;
  }
});

$("tracking-toggle").addEventListener("click", () => {
  $("lookup").hidden = !$("lookup").hidden;
  $("tracking-toggle").setAttribute("aria-expanded", String(!$("lookup").hidden));
  if (!$("lookup").hidden) $("lookup-code").focus();
});

$("lookup").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  const match = /^(?:CC-)?(\d{1,10})$/i.exec($("lookup-code").value.trim());
  if (!match || Number(match[1]) === 0) {
    notice("student-status", "Escribe un código válido, por ejemplo CC-0004.", true);
    return;
  }
  const revision = ++lookupRevision;
  button.disabled = true;
  try {
    const item = await api("/api/cases/" + Number(match[1]));
    if (revision !== lookupRevision) return;
    $("student-message").value = "";
    renderStudent(item);
    notice("student-status", "Caso encontrado.");
  } catch (error) {
    if (revision === lookupRevision) notice("student-status", error.message, true);
  } finally {
    button.disabled = false;
  }
});

$("reset-student").addEventListener("click", () => {
  ++lookupRevision;
  state.pendingChat = false;
  state.conversation = [];
  state.topic = "";
  $("student-message").value = "";
  renderStudent(null);
  notice("student-status", "");
  $("student-message").focus();
});

for (const example of document.querySelectorAll("[data-example]")) {
  example.addEventListener("click", () => {
    $("student-message").value = example.dataset.example;
    $("student-form").requestSubmit();
  });
}

async function staffAction(action, button, body = {}) {
  const current = state.staff;
  if (!current) return;
  const requestId = staffRevision;
  button.disabled = true;
  notice("staff-feedback", action === "draft" ? "Redactando borrador…" : "Guardando…");
  try {
    const result = await api("/api/cases/" + current.id + "/" + action, body);
    if (requestId !== staffRevision) return;
    if (action === "draft") {
      $("staff-reply").value = result.borrador;
      $("draft-origin").textContent = result.origen + " · " + result.detalle;
      $("draft-step").textContent = "Siguiente paso: " + result.siguiente_paso;
      notice("staff-feedback", "Revisa el borrador antes de publicar.");
    } else {
      renderStaff(result);
      notice("staff-feedback", action === "resolve" ? "Respuesta publicada en el chat del estudiante." : "El caso está en atención.");
      await loadQueue();
    }
  } catch (error) {
    if (requestId === staffRevision) notice("staff-feedback", error.message, true);
  } finally {
    button.disabled = false;
  }
}

$("take-case").addEventListener("click", () => staffAction("take", $("take-case")));
$("draft").addEventListener("click", () => staffAction("draft", $("draft")));
$("reply-form").addEventListener("submit", (event) => {
  event.preventDefault();
  staffAction("resolve", $("resolve"), {response: $("staff-reply").value});
});
setInterval(refreshStudent, 2500);
