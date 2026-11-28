import { DurableObject } from "cloudflare:workers";

interface Env {
  CONTAINER: DurableObjectNamespace;
  DATABASE_URL: string;
}

export class CaseLogContainer extends DurableObject<Env> {
  readonly #container: Container;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    if (!ctx.container) {
      throw new Error("The Container runtime is not attached");
    }
    this.#container = ctx.container;
  }

  override async fetch(request: Request): Promise<Response> {
    if (!this.#container.running) {
      this.#container.start({
        env: { DATABASE_URL: this.env.DATABASE_URL },
      });
    }
    const url = new URL(request.url);
    url.protocol = "http:";
    return this.#container.getTcpPort(8000).fetch(new Request(url, request));
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const id = env.CONTAINER.idFromName("case-log");
    return env.CONTAINER.get(id).fetch(request);
  },
} satisfies ExportedHandler<Env>;
