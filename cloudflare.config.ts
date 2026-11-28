import { bindings, defineConfig, defineContainer, exports as configExports } from "cf/config";
import * as entrypoint from "./src/worker.ts" with { type: "cf-worker" };

const workerName = "case-log";

const api = defineContainer({
  name: "case-log-api",
  image: { dockerfile: "./Dockerfile" },
  instanceType: "lite",
  maxInstances: 1,
});

export default defineConfig({
  worker: {
    name: workerName,
    entrypoint,
    compatibilityDate: "2026-11-28",
    observability: { enabled: true },
    exports: {
      CaseLogContainer: configExports.durableObject({
        storage: "sqlite",
        container: api,
      }),
    },
    env: {
      CONTAINER: bindings.durableObject({
        worker: workerName,
        exportName: "CaseLogContainer",
      }),
      DATABASE_URL: bindings.secret(),
    },
  },
  containers: [api],
});
