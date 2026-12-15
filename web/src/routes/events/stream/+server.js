export const trailingSlash = "always";
import { bus } from "$lib/server/store";
import { error } from "@sveltejs/kit";
export function GET({ locals, request }) {
  if (!locals.me) error(401);
  const channel = String(locals.sim);
  let stop;
  return new Response(
    new ReadableStream({
      start(controller) {
        const send = (text) => controller.enqueue(new TextEncoder().encode(text + "\n\n"));
        const update = () => send("data: refresh");
        const timer = setInterval(() => send(": ping"), 15000);
        bus.on(channel, update);
        stop = () => {
          clearInterval(timer);
          bus.off(channel, update);
          request.signal.removeEventListener("abort", stop);
        };
        request.signal.addEventListener("abort", stop);
        update();
      },
      cancel() {
        stop();
      },
    }),
    { headers: { "Content-Type": "text/event-stream", "X-Accel-Buffering": "no" } }
  );
}
