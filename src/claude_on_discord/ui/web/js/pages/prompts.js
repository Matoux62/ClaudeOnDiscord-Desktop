import { call, state } from "../api.js";
import { ask, button, h, segmented } from "../dom.js";

const KINDS = [["text", "Personality"], ["moderation", "Timeouts"]];
const HELP = {
  text: "Who the bot is and how it writes. {bot_name} is replaced by its name.",
  moderation: "Rules added to the prompt when Claude can time someone out. Whatever you write, it can only do 1 or 5 minutes.",
};
const SAVE_DELAY_MS = 600;
const SAMPLE = "[21:02] Lea: who's up for a game tonight\n[21:03] Paul: Claude are you in or do you have another excuse?";

export function mount(root) {
  let kind = "text";
  let name = state.prompts[kind].active;
  let timer = 0;
  let saving = Promise.resolve();

  const list = h("div", { class: "prompt-items" });
  const head = h("div", { class: "row" });
  const help = h("p", { class: "muted small" });
  const status = h("span", { class: "muted small", role: "status" });
  const area = h("textarea", { "aria-label": "Prompt", spellcheck: "false", oninput: schedule, onblur: flush });

  const sample = h("textarea", { "aria-label": "Sample conversation", value: SAMPLE, spellcheck: "false" });
  const result = h("div", { class: "result muted" }, "Claude's reply will show up here.");
  const tryPanel = h("section", { class: "try" },
    h("div", { class: "row" }, h("h2", {}, "Try it"),
      h("span", { class: "muted small grow" }, "Nothing is sent to Discord."),
      button("Run", tryIt, { icon: "spark" })),
    sample, result);

  root.append(h("div", { class: "prompts" },
    h("nav", { class: "prompt-list", "aria-label": "Prompts" },
      segmented(KINDS, kind, async (k) => {
        await flush();
        kind = k;
        name = library().active;
        draw();
      }, "Kind of prompt"),
      list, button("New prompt", () => create("My prompt", ""), { icon: "plus", kind: "quiet" })),
    h("div", { class: "prompt-editor" }, h("div", {}, head, help), area, tryPanel)));

  const library = () => state.prompts[kind];
  const prompt = () => library().prompts.find((p) => p.name === name) ?? library().prompts[0];

  function draw() {
    const p = prompt();
    name = p.name;
    const active = name === library().active;
    list.replaceChildren(...library().prompts.map((item) => h("button", {
      class: "prompt-item", type: "button", "aria-current": item.name === name ? "true" : undefined,
      onclick: async () => { await flush(); name = item.name; draw(); },
    }, h("span", { class: "grow ellipsis" }, item.name),
    item.name === library().active && h("span", { class: "tag on" }, "Active"))));
    head.replaceChildren(...[
      h("h1", { class: "ellipsis" }, name), status, h("span", { class: "grow" }),
      !p.builtin && button("Rename", rename, { kind: "quiet" }),
      !p.builtin && button("Delete", remove, { kind: "quiet danger" }),
      button(p.builtin ? "Duplicate to edit" : "Duplicate", () => create(p.builtin ? "My prompt" : `${name} copy`, area.value),
        { icon: "copy", kind: p.builtin && active ? "primary" : "" }),
      !active && button("Use this prompt", activate, { icon: "check", kind: "primary" }),
    ].filter(Boolean));
    status.textContent = "";
    help.textContent = p.builtin ? "The original prompt is read-only. Duplicate it to change it."
      : HELP[kind];
    area.value = p.text;
    area.readOnly = p.builtin;
    tryPanel.hidden = kind !== "text";
  }

  function schedule() {
    status.textContent = "Editing…";
    clearTimeout(timer);
    timer = setTimeout(flush, SAVE_DELAY_MS);
  }

  function flush() {
    clearTimeout(timer);
    const p = prompt();
    if (p.builtin || area.value === p.text) return saving;
    const [targetKind, target, text] = [kind, name, area.value];
    p.text = text;
    saving = saving.then(async () => {
      try {
        state.prompts = await call("save_prompt", targetKind, target, text);
        if (targetKind === kind && target === name) status.textContent = area.value === text ? "Saved" : "Editing…";
      } catch (e) {
        status.textContent = `Not saved: ${e.message}`;
      }
    });
    return saving;
  }

  async function create(suggestion, text) {
    await flush();
    const answer = await ask({
      title: "New prompt", fields: [{ name: "name", label: "Name", value: suggestion, maxlength: 40 }], confirm: "Create",
    });
    if (!answer) return;
    const created = await call("create_prompt", kind, answer.name, text);
    state.prompts = created.prompts;
    name = created.name;
    draw();
    area.focus();
  }

  async function rename() {
    await flush();
    const answer = await ask({
      title: "Rename this prompt", fields: [{ name: "name", label: "Name", value: name, maxlength: 40 }], confirm: "Rename",
    });
    if (!answer) return;
    const renamed = await call("rename_prompt", kind, name, answer.name);
    state.prompts = renamed.prompts;
    name = renamed.name;
    draw();
  }

  async function remove() {
    await flush();
    const ok = await ask({ title: `Delete "${name}"?`, text: "Its text will be lost.", confirm: "Delete", danger: true });
    if (!ok) return;
    state.prompts = await call("delete_prompt", kind, name);
    name = library().active;
    draw();
  }

  async function activate() {
    await flush();
    state.prompts = await call("activate_prompt", kind, name);
    draw();
  }

  async function tryIt() {
    result.className = "result muted";
    result.textContent = "Claude is writing…";
    try {
      result.textContent = (await call("try_prompt", area.value, sample.value)) || "(empty reply)";
      result.className = "result";
    } catch (e) {
      result.textContent = e.message;
    }
  }

  draw();
  return { unmount: flush };
}
