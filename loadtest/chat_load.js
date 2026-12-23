import ws from "k6/ws";
import { check } from "k6";
import { Counter, Trend } from "k6/metrics";

const USERS = Number(__ENV.USERS || 200);
const MSG_COUNT = 105;

const delay = new Trend("msg_latency", true);
const sent = new Counter("msg_sent");
const got = new Counter("msg_echoed");
const errors = new Counter("ws_errors");

export const options = {
  scenarios: {
    chat: { executor: "per-vu-iterations", vus: USERS, iterations: 1, maxDuration: "2m30s" },
  },
  thresholds: {
    checks: ["rate>0.99"],
    msg_latency: ["p(95)<500"],
    ws_errors: ["count==0"],
  },
};

export default function () {
  const name = `user_${__VU}`;
  const res = ws.connect(`ws://127.0.0.1:8000/ws/${name}`, {}, (socket) => {
    let i = 0;
    let done = false;

    socket.on("open", () => {
      socket.setInterval(() => {
        if (i >= MSG_COUNT) return;
        i++;
        socket.send(JSON.stringify({ text: String(Date.now()) }));
        sent.add(1);
      }, 1000);
      socket.setTimeout(() => {
        done = true;
        socket.close();
      }, 120000);
    });

    socket.on("message", (raw) => {
      const msg = JSON.parse(raw);
      if (msg.type === "message" && msg.username === name) {
        got.add(1);
        delay.add(Date.now() - Number(msg.text));
      }
    });

    socket.on("error", () => errors.add(1));
    socket.on("close", () => {
      if (!done) errors.add(1);
    });
  });

  check(res, { connected: (r) => r && r.status === 101 });
}
