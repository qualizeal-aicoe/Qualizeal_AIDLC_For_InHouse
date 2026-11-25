// Runs Next.js with every usage-data switch off: Next.js's own (NEXT_TELEMETRY_DISABLED) and CopilotKit's
// (COPILOTKIT_TELEMETRY_DISABLED, DO_NOT_TRACK). `npm run dev`, `build` and `start` all come through here, on any OS.
import { spawn } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const env = { ...process.env, NEXT_TELEMETRY_DISABLED: "1", COPILOTKIT_TELEMETRY_DISABLED: "true", DO_NOT_TRACK: "1" };
const child = spawn(process.execPath, [require.resolve("next/dist/bin/next"), ...process.argv.slice(2)], { stdio: "inherit", env });
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => child.kill(signal));
child.on("exit", (code, signal) => process.exit(code ?? (signal ? 1 : 0)));
