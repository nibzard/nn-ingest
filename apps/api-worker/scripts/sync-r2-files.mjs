import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync, statSync, existsSync, writeFileSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

function parseArgs(argv) {
  const args = {
    bucket: null,
    env: null,
    dataDir: null,
    dryRun: false,
    deleteMissing: false,
    useChecksum: false,
    offset: 0,
    limit: null,
    concurrency: 8,
    include: new Set(["raw", "indexes"]),
    manifest: null,
  };

  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (token === "--") {
      continue;
    }
    if (token === "--bucket") {
      args.bucket = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
    if (token === "--env") {
      args.env = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
    if (token === "--data-dir") {
      args.dataDir = argv[index + 1] ?? null;
      index += 1;
      continue;
    }
    if (token === "--offset") {
      args.offset = Number.parseInt(argv[index + 1] ?? "0", 10) || 0;
      index += 1;
      continue;
    }
    if (token === "--limit") {
      const parsed = Number.parseInt(argv[index + 1] ?? "", 10);
      args.limit = Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
      index += 1;
      continue;
    }
    if (token === "--concurrency") {
      const parsed = Number.parseInt(argv[index + 1] ?? "8", 10);
      args.concurrency = Number.isFinite(parsed) && parsed > 0 ? parsed : 8;
      index += 1;
      continue;
    }
    if (token === "--include") {
      args.include = new Set(
        String(argv[index + 1] ?? "")
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
      );
      index += 1;
      continue;
    }
    if (token === "--dry-run") {
      args.dryRun = true;
      continue;
    }
    if (token === "--delete-missing") {
      args.deleteMissing = true;
      continue;
    }
    if (token === "--use-checksum") {
      args.useChecksum = true;
      continue;
    }
    if (token === "--manifest") {
      args.manifest = argv[index + 1] ?? null;
      index += 1;
    }
  }

  if (!args.bucket) {
    throw new Error("Usage: node sync-r2-files.mjs --bucket <bucket> [--env <env>] [--dry-run]");
  }
  return args;
}

function listFiles(rootDir) {
  const entries = [];
  for (const name of readdirSync(rootDir)) {
    const fullPath = path.join(rootDir, name);
    const stat = statSync(fullPath);
    if (stat.isDirectory()) {
      entries.push(...listFiles(fullPath));
    } else if (stat.isFile()) {
      entries.push(fullPath);
    }
  }
  return entries;
}

function defaultManifestPath(repoRoot, envName, bucketName) {
  const safeEnv = (envName ?? "default").replace(/[^a-zA-Z0-9_-]+/g, "-");
  const safeBucket = bucketName.replace(/[^a-zA-Z0-9_-]+/g, "-");
  return path.join(repoRoot, "build", "r2-sync-manifests", `${safeEnv}-${safeBucket}.json`);
}

function sha256File(filePath) {
  const digest = createHash("sha256");
  digest.update(readFileSync(filePath));
  return digest.digest("hex");
}

function signatureFor(filePath, stat, useChecksum) {
  if (useChecksum) {
    return {
      size: stat.size,
      mtimeMs: stat.mtimeMs,
      sha256: sha256File(filePath),
    };
  }
  return {
    size: stat.size,
    mtimeMs: stat.mtimeMs,
  };
}

function signaturesEqual(left, right) {
  if (!left || !right) {
    return false;
  }
  return left.size === right.size && left.mtimeMs === right.mtimeMs && left.sha256 === right.sha256;
}

function writeManifest(manifestPath, manifest) {
  mkdirSync(path.dirname(manifestPath), { recursive: true });
  writeFileSync(manifestPath, JSON.stringify(manifest, null, 2), "utf-8");
}

function runWrangler(args) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [wranglerBin, ...args], {
      cwd: workerDir,
      stdio: ["ignore", "pipe", "pipe"],
    });

    let stdout = "";
    let stderr = "";

    child.stdout.on("data", (chunk) => {
      stdout += String(chunk);
    });
    child.stderr.on("data", (chunk) => {
      stderr += String(chunk);
    });

    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
        return;
      }

      const message = [stdout.trim(), stderr.trim()].filter(Boolean).join("\n");
      reject(new Error(message || `wrangler exited with code ${code ?? "unknown"}`));
    });
  });
}

async function runPool(items, concurrency, worker) {
  const workerCount = Math.max(1, Math.min(concurrency, items.length || 1));
  let nextIndex = 0;

  async function consume() {
    while (true) {
      const currentIndex = nextIndex;
      nextIndex += 1;
      if (currentIndex >= items.length) {
        return;
      }
      await worker(items[currentIndex], currentIndex);
    }
  }

  await Promise.all(Array.from({ length: workerCount }, () => consume()));
}

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const workerDir = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(workerDir, "..", "..");
const wranglerBin = path.resolve(repoRoot, "node_modules", "wrangler", "bin", "wrangler.js");

if (!existsSync(wranglerBin)) {
  throw new Error(`Wrangler binary not found at ${wranglerBin}. Run "corepack pnpm install" first.`);
}

const args = parseArgs(process.argv.slice(2));
const dataDir = path.resolve(repoRoot, args.dataDir ?? "data");
const manifestPath = path.resolve(
  repoRoot,
  args.manifest ?? defaultManifestPath(repoRoot, args.env, args.bucket),
);
const sourceDirs = [];
if (args.include.has("raw")) {
  sourceDirs.push(path.join(dataDir, "raw"));
}
if (args.include.has("indexes")) {
  sourceDirs.push(path.join(dataDir, "indexes"));
}

const files = sourceDirs
  .filter((dirPath) => existsSync(dirPath))
  .flatMap((dirPath) => listFiles(dirPath))
  .sort((left, right) => left.localeCompare(right));
const previousManifest = existsSync(manifestPath)
  ? JSON.parse(readFileSync(manifestPath, "utf-8"))
  : { bucket: args.bucket, env: args.env, files: {} };
previousManifest.files ??= {};

const allEntries = files.map((file) => {
  const stat = statSync(file);
  const key = path.relative(dataDir, file).replaceAll(path.sep, "/");
  const signature = signatureFor(file, stat, args.useChecksum);
  const previous = previousManifest.files?.[key] ?? null;
  return {
    file,
    key,
    signature,
    changed: !signaturesEqual(signature, previous),
  };
});

const changedEntries = allEntries.filter((entry) => entry.changed);
const selected = changedEntries.slice(args.offset, args.limit === null ? undefined : args.offset + args.limit);
const selectedKeys = new Set(allEntries.map((entry) => entry.key));
const deleteCandidates = args.deleteMissing
  ? Object.keys(previousManifest.files ?? {}).filter((key) => !selectedKeys.has(key))
  : [];

console.log(
  JSON.stringify(
    {
      bucket: args.bucket,
      env: args.env,
      dataDir,
      manifestPath,
      dryRun: args.dryRun,
      totalFiles: files.length,
      changedFiles: changedEntries.length,
      selectedFiles: selected.length,
      deleteCandidates: deleteCandidates.length,
      offset: args.offset,
      limit: args.limit,
      concurrency: args.concurrency,
      useChecksum: args.useChecksum,
      deleteMissing: args.deleteMissing,
      include: Array.from(args.include),
    },
    null,
    2,
  ),
);

if (args.dryRun) {
  for (const file of selected) {
    const relativeFile = path.relative(repoRoot, file.file);
    console.log(`[dry-run] ${relativeFile} -> ${file.key}`);
  }

  for (const key of deleteCandidates) {
    console.log(`[dry-run] delete ${key}`);
  }
} else {
  const checkpointInterval = 100;
  let uploadedCount = 0;
  await runPool(selected, args.concurrency, async (file, index) => {
    await runWrangler([
      "r2",
      "object",
      "put",
      `${args.bucket}/${file.key}`,
      "--file",
      file.file,
      "--remote",
      ...(args.env ? ["--env", args.env] : []),
      "--config",
      "wrangler.toml",
    ]);

    previousManifest.files[file.key] = file.signature;
    uploadedCount += 1;

    if (
      uploadedCount % checkpointInterval === 0 ||
      uploadedCount === selected.length
    ) {
      previousManifest.generatedAt = new Date().toISOString();
      writeManifest(manifestPath, previousManifest);
    }

    if (uploadedCount <= 5 || uploadedCount % 250 === 0 || uploadedCount === selected.length) {
      console.log(
        `[upload ${uploadedCount}/${selected.length}] ${path.relative(repoRoot, file.file)} -> ${file.key} (slot ${index + 1})`,
      );
    }
  });

  let deletedCount = 0;
  await runPool(deleteCandidates, args.concurrency, async (key) => {
    await runWrangler([
      "r2",
      "object",
      "delete",
      `${args.bucket}/${key}`,
      "--remote",
      ...(args.env ? ["--env", args.env] : []),
      "--config",
      "wrangler.toml",
    ]);

    delete previousManifest.files[key];
    deletedCount += 1;

    if (
      deletedCount % checkpointInterval === 0 ||
      deletedCount === deleteCandidates.length
    ) {
      previousManifest.generatedAt = new Date().toISOString();
      writeManifest(manifestPath, previousManifest);
    }

    if (deletedCount <= 5 || deletedCount % 250 === 0 || deletedCount === deleteCandidates.length) {
      console.log(`[delete ${deletedCount}/${deleteCandidates.length}] ${key}`);
    }
  });
}

if (!args.dryRun) {
  writeManifest(manifestPath, {
    bucket: args.bucket,
    env: args.env,
    generatedAt: new Date().toISOString(),
    files: previousManifest.files,
  });
}
