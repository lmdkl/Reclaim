// Photon Spectrum (iMessage) <-> Python agent bridge. Local only.
// POST http://127.0.0.1:8790/send {"to": "+1...", "text": "..."} sends a message.
// Inbound messages are POSTed to AGENT_INBOUND (default http://127.0.0.1:8080/api/inbound) as {from, text}.
import http from "node:http";
import { Spectrum, text } from "spectrum-ts";
import { imessage } from "spectrum-ts/providers/imessage";

const INBOUND = process.env.AGENT_INBOUND ?? "http://127.0.0.1:8080/api/inbound";
const app = await Spectrum({
  projectId: process.env.SPECTRUM_PROJECT_ID,
  projectSecret: process.env.SPECTRUM_PROJECT_SECRET,
  providers: [imessage.config()],
});
const im = imessage(app);
console.log("spectrum connected");
if (process.argv.includes("--check")) process.exit(0);

async function send(to, body) {
  const space = await im.space(await im.user(to));
  await space.send(text(body));
}

http.createServer(async (req, res) => {
  if (req.method !== "POST" || req.url !== "/send") return res.writeHead(404).end();
  let raw = "";
  for await (const chunk of req) raw += chunk;
  try {
    const { to, text: body } = JSON.parse(raw);
    await send(to, body);
    res.writeHead(200).end('{"ok":true}');
  } catch (e) {
    console.error("send failed", e);
    res.writeHead(500).end(JSON.stringify({ ok: false, error: String(e) }));
  }
}).listen(8790, "127.0.0.1", () => console.log("bridge on 127.0.0.1:8790"));

for await (const [space, message] of app.messages) {
  if (message.direction !== "inbound" || message.content?.type !== "text") continue;
  const from = message.sender?.id ?? "";
  const body = message.content.text;
  console.log("inbound", from, body);
  fetch(INBOUND, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ from, text: body }),
  }).catch((e) => console.error("forward failed", e.message));
}
