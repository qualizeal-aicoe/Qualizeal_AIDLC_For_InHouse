// A stand-in for the knowledge service (the hybrid kit's POST /api/ask), for story RD-15's suite. It answers every
// question from a handbook written in Markdown, with a link, an image and an HTML tag in it, as real documents can be;
// the page must show that answer as text and fetch nothing it names (TC-RD15-08).
import { createServer } from "node:http";

const port = Number(process.env.KNOWLEDGE_PORT || 8794);
const ANSWER = "Refunds are accepted within **30 days** of delivery. Use [the claim form](https://claims.example.invalid/form). "
  + '![](https://pixel.example.invalid/p.png) <img src="https://pixel.example.invalid/p.png">';

createServer((req, res) => {
  if (req.method === "GET" && req.url === "/health") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end('{"status":"ok"}');
  }
  if (req.method !== "POST" || req.url !== "/api/ask") {
    res.writeHead(404);
    return res.end();
  }
  req.resume();
  req.on("end", () => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ text: ANSWER, citations: [{ doc_title: "Returns handbook", section: "Refund window" }] }));
  });
}).listen(port, "127.0.0.1");
