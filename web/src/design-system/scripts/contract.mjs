/**
 * Parse `core/tokens/contract.md` into structured tokens and contrast pairs.
 * Pure JS (no Node built-ins) so it can be shared between check-ds and playground.
 */

function stripBackticks(value) {
  const trimmed = value.trim();
  const match = trimmed.match(/^`([^`]+)`$/);
  return match ? match[1].trim() : trimmed;
}

function splitTableRow(line) {
  const trimmed = line.trim();
  if (!trimmed.startsWith('|')) return null;
  const inner = trimmed.replace(/^\|/, '').replace(/\|$/, '');
  return inner.split('|').map((cell) => cell.trim());
}

function isSeparatorRow(cells) {
  return cells.every((cell) => /^:?-{2,}:?$/.test(cell));
}

/**
 * @param {string} markdown
 * @returns {{
 *   tokens: { name: string; group: string; themed: boolean }[];
 *   pairs: { fg: string; bg: string; min: number }[];
 * }}
 */
export function parseContract(markdown) {
  const tokens = [];
  const pairs = [];
  let section = '';

  for (const line of markdown.split(/\r?\n/)) {
    const heading = line.match(/^##\s+(.+?)\s*$/);
    if (heading) {
      section = heading[1].trim().toLowerCase();
      continue;
    }

    const cells = splitTableRow(line);
    if (!cells || cells.length < 3 || isSeparatorRow(cells)) {
      continue;
    }

    if (section === 'token') {
      const firstCell = cells[0].trim();
      if (!/^`--[^`]+`$/.test(firstCell)) continue;
      const name = stripBackticks(firstCell);
      const group = cells[1].trim();
      const themedRaw = cells[2].trim().toLowerCase();
      if (themedRaw !== 'có' && themedRaw !== 'không') continue;
      tokens.push({
        name,
        group,
        themed: themedRaw === 'có',
      });
    } else if (section === 'cặp tương phản') {
      const firstCell = cells[0].trim();
      const secondCell = cells[1].trim();
      if (!/^`--[^`]+`$/.test(firstCell) || !/^`--[^`]+`$/.test(secondCell)) continue;
      const min = Number(cells[2].trim());
      if (Number.isNaN(min)) continue;
      pairs.push({
        fg: stripBackticks(firstCell),
        bg: stripBackticks(secondCell),
        min,
      });
    }
  }

  return { tokens, pairs };
}
