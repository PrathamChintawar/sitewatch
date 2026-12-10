import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontendRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const backendRoot = resolve(frontendRoot, "../backend");
const windowsPython = resolve(backendRoot, ".venv/Scripts/python.exe");
const unixPython = resolve(backendRoot, ".venv/bin/python");
const python = process.env.SITEWATCH_PYTHON
  ?? (existsSync(windowsPython) ? windowsPython : existsSync(unixPython) ? unixPython : "python");
const env = {
  ...process.env,
  DATABASE_URL: process.env.DATABASE_URL ?? "sqlite://",
};
const pythonResult = spawnSync(
  python,
  ["-c", "import json; from app.main import app; print(json.dumps(app.openapi()))"],
  { cwd: backendRoot, env, encoding: "utf8", maxBuffer: 10 * 1024 * 1024 },
);

if (pythonResult.error) throw pythonResult.error;
if (pythonResult.status !== 0) {
  process.stderr.write(pythonResult.stderr);
  process.exit(pythonResult.status ?? 1);
}

const tempRoot = mkdtempSync(resolve(tmpdir(), "sitewatch-openapi-"));
const schemaPath = resolve(tempRoot, "openapi.json");
const outputPath = resolve(frontendRoot, "src/lib/api/schema.d.ts");

try {
  writeFileSync(schemaPath, pythonResult.stdout, "utf8");
  const cliPath = resolve(frontendRoot, "node_modules/openapi-typescript/bin/cli.js");
  const generatorResult = spawnSync(
    process.execPath,
    [cliPath, schemaPath, "-o", outputPath],
    { cwd: frontendRoot, encoding: "utf8", maxBuffer: 10 * 1024 * 1024 },
  );
  if (generatorResult.error) throw generatorResult.error;
  if (generatorResult.status !== 0) {
    process.stderr.write(generatorResult.stderr);
    process.exit(generatorResult.status ?? 1);
  }
  process.stdout.write(generatorResult.stdout);
} finally {
  rmSync(tempRoot, { recursive: true, force: true });
}

if (!readFileSync(outputPath, "utf8").includes("export interface paths")) {
  throw new Error("OpenAPI generation did not produce the expected paths type.");
}
