import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { clampRgb, parse, toGamut, wcagContrast } from 'culori';
import { parseContract } from './contract.mjs';

const CODE_ROOTS = ['core', 'systems', 'playground'];
const CODE_EXTENSIONS = new Set(['.ts', '.tsx', '.js', '.jsx', '.mjs', '.css', '.html']);
const IGNORED_DIRS = new Set(['node_modules', 'dist', '.next']);

const HEX_COLOR_RE =
  /(?<![\w&])(?<!href=["'])#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![\w-])/g;
const COLOR_FN_RE = /(?<![\w-])(?:rgba?|hsla?|oklch|oklab)\s*\(/gi;
const PALETTE_CLASS_RE =
  /(?<![\w-])(bg|text|border|ring|outline|fill|stroke|from|via|to|divide|placeholder|caret|accent|decoration|shadow)-((slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}|white|black)(?![\w-])/g;

const ARBITRARY_PREFIX_RE = /(?:^|[\s"'`:!])(-?[a-z][a-z0-9-]*)-$/i;
const VARIANT_SUFFIX_RE = /^(?:\/[\w-]+)?:/;

const toSrgb = toGamut('rgb');

function toPosix(p) {
  return p.split(path.sep).join('/');
}

function isTokensCss(relPath) {
  return /^systems\/[^/]+\/tokens\.css$/.test(relPath);
}

function isTestFile(fileName) {
  return /\.test\.[^/]+$/.test(fileName);
}

function collectCodeFiles(root) {
  const results = [];

  function walk(dir) {
    if (!fs.existsSync(dir)) return;
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (IGNORED_DIRS.has(entry.name)) continue;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        const ext = path.extname(entry.name).toLowerCase();
        if (!CODE_EXTENSIONS.has(ext)) continue;
        if (isTestFile(entry.name)) continue;
        const rel = toPosix(path.relative(root, full));
        if (isTokensCss(rel)) continue;
        results.push({ full, rel });
      }
    }
  }

  for (const sub of CODE_ROOTS) {
    walk(path.join(root, sub));
  }

  results.sort((a, b) => a.rel.localeCompare(b.rel));
  return results;
}

function findArbitraryValues(line) {
  const matches = [];
  let i = 0;

  while (i < line.length) {
    if (line[i] !== '[') {
      i += 1;
      continue;
    }

    let depth = 1;
    let j = i + 1;
    while (j < line.length && depth > 0) {
      if (line[j] === '[') depth += 1;
      else if (line[j] === ']') depth -= 1;
      j += 1;
    }

    if (depth !== 0) {
      i += 1;
      continue;
    }

    const closeIdx = j - 1;
    const after = line.slice(closeIdx + 1);

    // Skip arbitrary variants such as data-[state=open]:, [&>svg]:, group-data-[state=open]/item:
    if (VARIANT_SUFFIX_RE.test(after)) {
      i = closeIdx + 1;
      continue;
    }

    const before = line.slice(0, i);
    const prefixMatch = before.match(ARBITRARY_PREFIX_RE);
    if (prefixMatch) {
      const utility = `${prefixMatch[1]}-${line.slice(i, closeIdx + 1)}`;
      matches.push(utility);
    }

    i = closeIdx + 1;
  }

  return matches;
}

function scanCodeFile(fullPath, relPath) {
  const findings = [];
  const content = fs.readFileSync(fullPath, 'utf8');
  const lines = content.split(/\r?\n/);

  for (let idx = 0; idx < lines.length; idx += 1) {
    const line = lines[idx];
    const lineNo = idx + 1;

    HEX_COLOR_RE.lastIndex = 0;
    for (const m of line.matchAll(HEX_COLOR_RE)) {
      findings.push({
        rule: 'DS-CORE-01',
        file: relPath,
        line: lineNo,
        message: `Không dùng mã màu hex "${m[0]}" ngoài systems/*/tokens.css`,
      });
    }

    COLOR_FN_RE.lastIndex = 0;
    for (const m of line.matchAll(COLOR_FN_RE)) {
      findings.push({
        rule: 'DS-CORE-01',
        file: relPath,
        line: lineNo,
        message: `Không dùng hàm màu "${m[0].trim()}" ngoài systems/*/tokens.css`,
      });
    }

    PALETTE_CLASS_RE.lastIndex = 0;
    for (const m of line.matchAll(PALETTE_CLASS_RE)) {
      findings.push({
        rule: 'DS-CORE-01',
        file: relPath,
        line: lineNo,
        message: `Không dùng class màu palette Tailwind "${m[0]}" ngoài systems/*/tokens.css`,
      });
    }

    for (const utility of findArbitraryValues(line)) {
      findings.push({
        rule: 'DS-CORE-02',
        file: relPath,
        line: lineNo,
        message: `Không dùng giá trị arbitrary Tailwind "${utility}"`,
      });
    }
  }

  return findings;
}

function parseTokenCss(css) {
  const clean = css
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(
      /(?<=^|[;{}])\s*@[a-z-]+(?:url\(\s*[^"'\s(){}]+\s*\)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^{};"'])*;/gi,
      '',
    );
  const light = new Map();
  const dark = new Map();

  const blockRe = /([^{}]+)\{([^{}]*)\}/g;
  for (const match of clean.matchAll(blockRe)) {
    const selectors = match[1]
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const body = match[2];

    const isRoot = selectors.includes(':root');
    const isDark = selectors.some((s) => s === '.dark' || s === 'html.dark');
    if (!isRoot && !isDark) continue;

    const declRe = /(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);/g;
    for (const decl of body.matchAll(declRe)) {
      const name = decl[1].trim();
      const value = decl[2].trim();
      if (isRoot) light.set(name, value);
      if (isDark) dark.set(name, value);
    }
  }

  return { light, dark };
}

function resolveCssVar(name, vars, seen = new Set()) {
  if (seen.has(name)) return null;
  const raw = vars.get(name);
  if (raw === undefined) return null;

  const trimmed = raw.trim();
  const varMatch = trimmed.match(/^var\(\s*(--[a-zA-Z0-9_-]+)(?:\s*,\s*([^)]+))?\s*\)$/);
  if (!varMatch) return trimmed;

  const target = varMatch[1];
  const fallback = varMatch[2]?.trim();
  const nextSeen = new Set(seen);
  nextSeen.add(name);

  if (vars.has(target)) {
    return resolveCssVar(target, vars, nextSeen);
  }
  return fallback ?? null;
}

function listSystemTokenFiles(root) {
  const systemsDir = path.join(root, 'systems');
  if (!fs.existsSync(systemsDir)) return [];

  const entries = fs.readdirSync(systemsDir, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const tokensPath = path.join(systemsDir, entry.name, 'tokens.css');
    if (fs.existsSync(tokensPath)) {
      files.push({
        system: entry.name,
        full: tokensPath,
        rel: toPosix(path.relative(root, tokensPath)),
      });
    }
  }

  files.sort((a, b) => a.system.localeCompare(b.system));
  return files;
}

function checkSystemTokens(systemFile, contract) {
  const findings = [];
  const css = fs.readFileSync(systemFile.full, 'utf8');
  const { light, dark } = parseTokenCss(css);

  for (const token of contract.tokens) {
    const varName = token.name.startsWith('--') ? token.name : `--ds-${token.name}`;
    if (!light.has(varName)) {
      findings.push({
        rule: 'DS-CORE-03',
        file: systemFile.rel,
        message: `Thiếu token ${varName} ở chế độ light`,
      });
    }
    if (token.themed && !dark.has(varName)) {
      findings.push({
        rule: 'DS-CORE-03',
        file: systemFile.rel,
        message: `Thiếu token ${varName} ở chế độ dark`,
      });
    }
  }

  const themedSet = new Set(
    contract.tokens
      .filter((t) => t.themed)
      .map((t) => (t.name.startsWith('--') ? t.name : `--ds-${t.name}`)),
  );

  const themes = [
    { name: 'light', vars: light },
    { name: 'dark', vars: new Map([...light, ...dark]) },
  ];

  for (const { name: themeName, vars } of themes) {
    for (const pair of contract.pairs) {
      const fgName = pair.fg.startsWith('--') ? pair.fg : `--ds-${pair.fg}`;
      const bgName = pair.bg.startsWith('--') ? pair.bg : `--ds-${pair.bg}`;

      // Skip contrast evaluation if either token is already missing in this theme (DS-CORE-03).
      if (themeName === 'light' && (!light.has(fgName) || !light.has(bgName))) continue;
      if (themeName === 'dark') {
        if ((themedSet.has(fgName) && !dark.has(fgName)) || !vars.has(fgName)) continue;
        if ((themedSet.has(bgName) && !dark.has(bgName)) || !vars.has(bgName)) continue;
      }

      const fgRaw = resolveCssVar(fgName, vars);
      const bgRaw = resolveCssVar(bgName, vars);

      if (!fgRaw || !bgRaw) {
        findings.push({
          rule: 'DS-CORE-04',
          file: systemFile.rel,
          message: `Không giải được màu cho cặp ${fgName} trên ${bgName} ở chế độ ${themeName}`,
        });
        continue;
      }

      const fgParsed = parse(fgRaw);
      const bgParsed = parse(bgRaw);

      if (!fgParsed || !bgParsed) {
        findings.push({
          rule: 'DS-CORE-04',
          file: systemFile.rel,
          message: `Không đọc được giá trị màu cho cặp ${fgName} trên ${bgName} ở chế độ ${themeName}`,
        });
        continue;
      }

      const fgTransparent = fgParsed.alpha !== undefined && fgParsed.alpha < 1;
      const bgTransparent = bgParsed.alpha !== undefined && bgParsed.alpha < 1;

      if (fgTransparent || bgTransparent) {
        findings.push({
          rule: 'DS-CORE-04',
          file: systemFile.rel,
          message: `Màu trong suốt không được dùng trong cặp tương phản ${fgName} trên ${bgName} ở chế độ ${themeName}`,
        });
        continue;
      }

      const fgRgb = clampRgb(toSrgb(fgParsed));
      const bgRgb = clampRgb(toSrgb(bgParsed));
      const ratio = wcagContrast(fgRgb, bgRgb);

      if (ratio < pair.min) {
        findings.push({
          rule: 'DS-CORE-04',
          file: systemFile.rel,
          message: `Tương phản ${fgName} trên ${bgName} ở chế độ ${themeName} đạt ${ratio.toFixed(2)}:1 (cần ≥ ${pair.min}:1)`,
        });
      }
    }
  }

  return findings;
}

function isInsideDir(filePath, dirPath) {
  const rel = path.relative(dirPath, filePath);
  return rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel));
}

function collectScanFiles(scanDirs, absRoot, cwd) {
  const results = [];
  const seen = new Set();

  function walk(dir) {
    if (!fs.existsSync(dir)) return;
    const absDir = path.resolve(dir);
    if (isInsideDir(absDir, absRoot)) return;
    const entries = fs.readdirSync(absDir, { withFileTypes: true });
    for (const entry of entries) {
      if (IGNORED_DIRS.has(entry.name)) continue;
      const full = path.resolve(absDir, entry.name);
      if (isInsideDir(full, absRoot)) continue;
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        if (seen.has(full)) continue;
        const ext = path.extname(entry.name).toLowerCase();
        if (!CODE_EXTENSIONS.has(ext)) continue;
        if (isTestFile(entry.name)) continue;
        seen.add(full);
        const rel = toPosix(path.relative(cwd, full));
        results.push({ full, rel });
      }
    }
  }

  for (const dir of scanDirs) {
    const absDir = path.resolve(cwd, dir);
    if (!fs.existsSync(absDir)) continue;
    const stat = fs.statSync(absDir);
    if (stat.isDirectory()) {
      walk(absDir);
    } else if (stat.isFile()) {
      if (isInsideDir(absDir, absRoot) || seen.has(absDir)) continue;
      const ext = path.extname(absDir).toLowerCase();
      if (!CODE_EXTENSIONS.has(ext) || isTestFile(path.basename(absDir))) continue;
      seen.add(absDir);
      results.push({ full: absDir, rel: toPosix(path.relative(cwd, absDir)) });
    }
  }

  results.sort((a, b) => a.rel.localeCompare(b.rel));
  return results;
}

function runCheckDs(root = process.cwd(), options = {}) {
  const absRoot = path.resolve(root);
  const cwd = options.cwd ? path.resolve(options.cwd) : process.cwd();
  const scanDirs = options.scanDirs ?? [];
  const findings = [];

  const codeFiles = collectCodeFiles(absRoot);
  for (const file of codeFiles) {
    findings.push(...scanCodeFile(file.full, file.rel));
  }

  const extraFiles = scanDirs.length > 0 ? collectScanFiles(scanDirs, absRoot, cwd) : [];
  for (const file of extraFiles) {
    findings.push(...scanCodeFile(file.full, file.rel));
  }

  const contractPath = path.join(absRoot, 'core', 'tokens', 'contract.md');
  const systemFiles = listSystemTokenFiles(absRoot);

  if (fs.existsSync(contractPath)) {
    const contract = parseContract(fs.readFileSync(contractPath, 'utf8'));
    for (const systemFile of systemFiles) {
      findings.push(...checkSystemTokens(systemFile, contract));
    }
  }

  return {
    findings,
    scannedFiles: codeFiles.length + extraFiles.length,
    systemCount: systemFiles.length,
  };
}

/**
 * Kiểm tra tuân thủ DS-CORE-01..04 cho thư mục gốc dự án.
 * @param {string} [root=process.cwd()]
 * @param {{ scanDirs?: string[]; cwd?: string }} [options]
 * @returns {{ rule: 'DS-CORE-01'|'DS-CORE-02'|'DS-CORE-03'|'DS-CORE-04'; file: string; line?: number; message: string }[]}
 */
export function checkDs(root = process.cwd(), options = {}) {
  return runCheckDs(root, options).findings;
}

function parseCliArgs(argv) {
  const scanDirs = [];
  let rootArg = null;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--scan') {
      const dir = argv[i + 1];
      if (!dir) {
        throw new Error('Thiếu đường dẫn thư mục sau --scan');
      }
      scanDirs.push(dir);
      i += 1;
    } else if (arg.startsWith('--scan=')) {
      const dir = arg.slice('--scan='.length);
      if (!dir) {
        throw new Error('Thiếu đường dẫn thư mục sau --scan=');
      }
      scanDirs.push(dir);
    } else if (arg.startsWith('-')) {
      throw new Error(`Cờ không hợp lệ: ${arg}`);
    } else if (rootArg === null) {
      rootArg = arg;
    }
  }
  return { rootArg, scanDirs };
}

const isMain =
  process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);

if (isMain) {
  let parsed;
  try {
    parsed = parseCliArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err instanceof Error ? err.message : String(err));
    process.exit(2);
  }

  const scriptDir = path.dirname(fileURLToPath(import.meta.url));
  const installedRoot = path.resolve(scriptDir, '..');
  const isInstalledMode = fs.existsSync(path.join(installedRoot, 'design-system.json'));

  let targetRoot;
  const scanDirs = [...parsed.scanDirs];
  if (parsed.rootArg) {
    targetRoot = path.resolve(parsed.rootArg);
  } else if (isInstalledMode) {
    targetRoot = installedRoot;
    if (scanDirs.length === 0) {
      scanDirs.push(path.dirname(installedRoot));
    }
  } else {
    targetRoot = process.cwd();
  }

  const { findings, scannedFiles, systemCount } = runCheckDs(targetRoot, {
    scanDirs,
    cwd: process.cwd(),
  });

  if (findings.length > 0) {
    for (const f of findings) {
      const loc = typeof f.line === 'number' ? `${f.file}:${f.line}` : f.file;
      console.log(`${loc} ${f.rule} ${f.message}`);
    }
    process.exit(1);
  }

  console.log(`check-ds: OK (${scannedFiles} file, ${systemCount} system)`);
  process.exit(0);
}
