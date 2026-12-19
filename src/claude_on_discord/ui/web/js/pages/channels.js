import { call, save, state } from "../api.js";
import { ask, button, fmt, h, icon, linkify, notice, toast, toggle } from "../dom.js";
import { syncIntercepts } from "../widgets.js";

const GROUP_SECONDS = 420;

const invite = () => call("invite");

export function mount(root) {
  let guildId = state.settings.last_guild;
  let channelId = "";
  let messages = [];
  let replyTo = null;

  const side = h("nav", { class: "channels", "aria-label": "Channels" });
  const main = h("div", { class: "conversation" });
  root.append(h("div", { class: "chat" }, side, main));

  const guild = () => state.guilds.find((g) => g.id === guildId);
  const channel = () => guild()?.channels.find((c) => c.id === channelId);

  function drawSide() {
    if (!guild()) guildId = state.guilds[0]?.id || "";
    if (!guildId) {
      side.replaceChildren(h("p", { class: "empty" }, "No server."));
      return;
    }
    const items = [h("select", {
      "aria-label": "Server", onchange: (e) => { guildId = e.target.value; drawSide(); },
    }, state.guilds.map((g) => h("option", { value: g.id, selected: g.id === guildId }, g.name)))];
    let category = null;
    for (const c of guild().channels) {
      if (c.category !== category) items.push(h("div", { class: "cat ellipsis" }, c.category || "No category"));
      category = c.category;
      items.push(h("button", {
        class: "channel", type: "button", "aria-current": c.id === channelId ? "true" : undefined, onclick: () => open(c.id),
      }, icon("hash"), h("span", { class: "grow ellipsis" }, c.name),
      state.settings.auto_channels.includes(c.id) && h("span", { class: "auto", title: "Replies to mentions" }, icon("bot"))));
    }
    items.push(h("div", { class: "invite" }, button("Add to a server", invite, { kind: "quiet", icon: "plus" })));
    const scroll = side.scrollTop;
    side.replaceChildren(...items);
    side.scrollTop = scroll;
  }

  function drawEmpty() {
    const [title, text] = state.status.state !== "online"
      ? ["The bot is offline", "Connect it with the button at the top left to see its channels."]
      : state.guilds.length
        ? ["Choose a channel", "Its messages will show up here as they arrive."]
        : ["The bot is not on any server", "Invite it to a server to see its channels."];
    main.replaceChildren(h("div"), h("div", { class: "empty" }, h("h2", {}, title), h("p", {}, text),
      state.status.state === "online" && !state.guilds.length && button("Invite the bot", invite, { kind: "primary", icon: "external" })));
  }

  const list = h("div", { class: "messages", tabindex: "0", "aria-label": "Messages" });

  const input = h("textarea", {
    rows: 1, maxlength: 2000, "aria-label": "Message",
    oninput: fit,
    onkeydown: (e) => {
      if (e.key === "Escape") setReply(null);
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
      e.preventDefault();
      sendButton.click();
    },
  });
  const sendButton = button("", send, { icon: "send", kind: "primary", title: "Send (Enter)" });

  const pending = h("div", { class: "stack" });
  const drawPending = () => syncIntercepts(pending, state.intercepts.filter((i) => i.channel === channelId));
  const replyBar = h("div", { class: "row small muted" });

  function setReply(message) {
    replyTo = message;
    replyBar.hidden = !message;
    if (!message) return;
    replyBar.replaceChildren(
      h("span", { class: "grow ellipsis" }, `Replying to ${message.author.name}: ${message.text}`),
      button("", () => setReply(null), { icon: "x", kind: "quiet", title: "Cancel the reply" }));
    input.focus();
  }

  function fit() {
    input.style.height = "auto";
    input.style.height = `${input.scrollHeight}px`;
  }

  async function send() {
    if (!input.value.trim()) return;
    await call("send", channelId, input.value, replyTo?.id || "");
    setReply(null);
    input.value = "";
    fit();
  }

  async function open(id) {
    channelId = id;
    drawSide();
    const c = channel();
    main.replaceChildren(
      h("header", {},
        h("div", { class: "grow" },
          h("h1", { class: "ellipsis" }, `# ${c.name}`),
          c.topic && h("div", { class: "muted small ellipsis", title: c.topic }, c.topic)),
        c.writable && h("label", { class: "check" },
          toggle(state.settings.auto_channels.includes(id), (on) => setAuto(id, on), "Reply to mentions"), "Reply to mentions"),
        c.writable && button("Make Claude react", () => call("react", id), { icon: "spark" })),
      list,
      h("div", { class: "composer" },
        !state.status.bot?.content_intent && notice(
        "Discord hides message text from the bot. Turn on Message Content Intent in the Developer Portal (Bot tab), then reconnect the bot."),
        pending,
        replyBar,
        h("div", { class: "box" }, input, sendButton)));
    drawPending();
    input.placeholder = c.writable ? `Write in #${c.name} as ${state.status.bot?.name}` : "The bot is not allowed to write here.";
    input.value = "";
    setReply(null);
    fit();
    input.disabled = sendButton.disabled = !c.writable;
    list.replaceChildren(h("p", { class: "empty" }, "Loading messages…"));
    try {
      const loaded = await call("open_channel", guildId, id);
      if (channelId !== id) return;
      messages = loaded;
      state.settings.last_guild = guildId;
      state.settings.last_channel = id;
      drawMessages(true);
    } catch (e) {
      if (channelId === id) list.replaceChildren(h("p", { class: "empty" }, e.message));
    }
  }

  async function setAuto(id, on) {
    const others = state.settings.auto_channels.filter((c) => c !== id);
    await save({ auto_channels: on ? [...others, id] : others });
    drawSide();
    if (on) toast("Claude will reply to mentions in this channel.");
  }

  function drawMessages(toBottom) {
    const stick = toBottom || list.scrollHeight - list.scrollTop - list.clientHeight < 80;
    let previous = null;
    list.replaceChildren(...messages.map((m) => {
      const first = !previous || previous.author.id !== m.author.id || m.reply || m.ts - previous.ts > GROUP_SECONDS;
      previous = m;
      return drawMessage(m, first);
    }));
    if (!messages.length) list.append(h("p", { class: "empty" }, "This channel is empty."));
    if (stick) list.scrollTop = list.scrollHeight;
  }

  function drawMessage(m, first) {
    const { author: a } = m;
    const empty = !m.text && !m.attachments.length && !m.stickers.length && !m.embeds.length;
    return h("article", { class: `message ${first ? "first" : ""} ${a.me ? "me" : ""}` },
      first && h("img", { class: "avatar", src: a.avatar, alt: "", loading: "lazy" }),
      h("div", { class: "body" },
        m.reply && h("div", { class: "reply-ref ellipsis" }, `↪ ${m.reply.author}: ${m.reply.text}`),
        first && h("div", {}, a.me ? h("span", { class: "author" }, a.name)
          : h("button", { class: "author", type: "button", title: "Choose what Claude calls them", onclick: () => rename(a) }, a.name), h("time", {}, fmt.dateTime(m.ts))),
        m.text && h("div", { class: "text" }, linkify(m.text), m.edited && h("span", { class: "muted small" }, " (edited)")),
        m.attachments.map((f) => h("a", { href: f.url, target: "_blank", rel: "noreferrer" },
          f.image ? h("img", { class: "attachment", src: f.url, alt: f.name, loading: "lazy" }) : f.name)),
        m.stickers.map((s) => h("div", { class: "muted" }, `Sticker: ${s}`)),
        !m.text && m.embeds.map((e) => h("div", { class: "muted" }, e)),
        empty && h("span", { class: "muted" }, state.status.bot?.content_intent ? "(empty message)" : "(text hidden by Discord)")),
      channel()?.writable && h("div", { class: "tools" },
        button("", () => setReply(m), { icon: "reply", kind: "quiet", title: "Reply" }),
        a.me && button("", () => remove(m), { icon: "trash", kind: "quiet danger", title: "Delete" })));
  }

  async function rename(author) {
    const answer = await ask({
      title: `What should Claude call ${author.discord_name}?`,
      text: "Leave empty to use their Discord name.",
      fields: [{
        name: "name", label: "Name", value: author.name === author.discord_name ? "" : author.name,
        placeholder: author.discord_name, maxlength: 40,
      }],
      confirm: "Save",
    });
    if (!answer) return;
    try {
      await call("set_name", author.id, answer.name);
    } catch (e) {
      toast(e.message, "bad");
      return;
    }
    const name = answer.name.trim() || author.discord_name;
    for (const m of messages) if (m.author.id === author.id) m.author.name = name;
    drawMessages();
  }

  async function remove(m) {
    const ok = await ask({
      title: "Delete this message?", text: "It will disappear from Discord for everyone.", confirm: "Delete", danger: true,
    });
    if (ok) await call("delete_message", channelId, m.id);
  }

  function start() {
    drawSide();
    const last = state.settings.last_channel;
    if (guild()?.channels.some((c) => c.id === last)) open(last);
    else drawEmpty();
  }

  start();
  return {
    on(kind, data) {
      if (kind === "guilds") {
        if (channel()) {
          drawSide();
        } else {
          channelId = "";
          start();
        }
      } else if (kind === "status" && !channelId) {
        drawEmpty();
      } else if (kind.startsWith("intercept")) {
        drawPending();
      } else if (kind === "message" && data.message.channel === channelId) {
        if (messages.some((m) => m.id === data.message.id)) return;
        messages = [...messages.slice(-199), data.message];
        drawMessages(data.message.author.me);
      } else if (kind === "message_edit") {
        messages = messages.map((m) => (m.id === data.message.id ? data.message : m));
        drawMessages();
      } else if (kind === "message_delete") {
        messages = messages.filter((m) => m.id !== data.id);
        drawMessages();
      }
    },
  };
}
