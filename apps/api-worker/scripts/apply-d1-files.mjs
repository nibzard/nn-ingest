import { spawnSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

function parseArgs(argv) {
  const args = {
    dir: null,
    database: null,
    mode: "--local",
    env: null,
  };

  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (token === "--dir") {
      args.dir = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
    if (token === "--database") {
      args.database = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
    if (token === "--local") {
      args.mode = "--local";
      continue;
    }
    if (token === "--remote") {
      args.mode = "--remote";
      continue;
    }
    if (token === "--env") {
      args.env = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
  }

  if (!args.dir || !args.database) {
    throw new Error("Usage: node apply-d1-files.mjs --dir <sql-dir> --database <name> [--local|--remote]");
  }
  return args;
}

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const workerDir = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(workerDir, "..", "..");
const wranglerBin = path.resolve(repoRoot, "node_modules", "wrangler", "bin", "wrangler.js");

if (!existsSync(wranglerBin)) {
  throw new Error(`Wrangler binary not found at ${wranglerBin}. Run "corepack pnpm install" first.`);
}

const args = parseArgs(process.argv.slice(2));
const sqlDir = path.resolve(workerDir, args.dir);
if (!existsSync(sqlDir)) {
  throw new Error(`SQL directory not found: ${sqlDir}`);
}

const files = readdirSync(sqlDir)
  .filter((entry) => entry.endsWith(".sql"))
  .sort((left, right) => left.localeCompare(right))
  .map((entry) => path.join(sqlDir, entry));

if (files.length === 0) {
  throw new Error(`No .sql files found in ${sqlDir}`);
}

for (const file of files) {
  const relativeFile = path.relative(repoRoot, file);
  console.log(`Applying ${relativeFile}`);
  const result = spawnSync(
    process.execPath,
    [
      wranglerBin,
      "d1",
      "execute",
      args.database,
      args.mode,
      "--config",
      "wrangler.toml",
      "--file",
      file,
      ...(args.env ? ["--env", args.env] : []),
    ],
    {
      cwd: workerDir,
      stdio: "inherit",
    },
  );

  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}
