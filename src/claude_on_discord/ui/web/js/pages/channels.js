import { state } from "../api.js";
import { h, icon } from "../dom.js";

export function mount(root) {
  let guildId = "";
  let channelId = "";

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
      }, icon("hash"), h("span", { class: "grow ellipsis" }, c.name)));
    }
    const scroll = side.scrollTop;
    side.replaceChildren(...items);
    side.scrollTop = scroll;
  }

  function drawEmpty() {
    const [title, text] = state.status.state !== "online"
      ? ["The bot is offline", "Connect it with the button at the top left to see its channels."]
      : state.guilds.length
        ? ["Choose a channel", "Its details will show up here."]
        : ["The bot is not on any server", "Invite it to a server to see its channels."];
    main.replaceChildren(h("div"), h("div", { class: "empty" }, h("h2", {}, title), h("p", {}, text)));
  }

  function open(id) {
    channelId = id;
    drawSide();
    const c = channel();
    main.replaceChildren(h("header", {},
      h("div", { class: "grow" },
        h("h1", { class: "ellipsis" }, `# ${c.name}`),
        c.topic && h("div", { class: "muted small ellipsis", title: c.topic }, c.topic))));
  }

  drawSide();
  drawEmpty();
  return {
    on(kind) {
      if (kind === "guilds") {
        drawSide();
        if (channel()) return;
        channelId = "";
        drawEmpty();
      } else if (kind === "status" && !channelId) {
        drawEmpty();
      }
    },
  };
}
