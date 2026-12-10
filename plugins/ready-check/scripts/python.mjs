import { spawnSync } from "node:child_process";

export const CANDIDATES = [["python3"], ["python"], ["py", "-3"]];
export const MINIMUM = [3, 9];
// Without UTF-8 mode, Windows Python reads paths and pipes as cp1252 and fails on non-Latin names.
export const ENV = { ...process.env, PYTHONUTF8: "1" };

// The probe runs on Python 2 too, so an old `python` is reported instead of crashing the entry point.
const PROBE = "import sys; print('%d.%d' % sys.version_info[:2])";

export function findPython() {
  const rejected = [];

  for (const [command, ...prefix] of CANDIDATES) {
    const probe = spawnSync(command, [...prefix, "-c", PROBE], { env: ENV, encoding: "utf8", timeout: 5000 });
    const version = probe.status === 0 ? probe.stdout.trim().match(/^(\d+)\.(\d+)$/) : null;

    if (!version) continue;
    const [major, minor] = [Number(version[1]), Number(version[2])];

    if (major > MINIMUM[0] || (major === MINIMUM[0] && minor >= MINIMUM[1])) {
      return { python: [command, ...prefix], rejected };
    }
    rejected.push(`${[command, ...prefix].join(" ")} (${major}.${minor})`);
  }
  return { python: null, rejected };
}
