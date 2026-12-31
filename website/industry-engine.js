// Safe formula engine for the industry playbooks. No eval: formulas are parsed.
const need = (ok, message) => { if (!ok) throw new Error(message); };

export function pmt(rate, periods, principal) {
  if (!(periods > 0)) return NaN;
  return rate === 0 ? principal / periods : (principal * rate) / (1 - (1 + rate) ** -periods);
}

export function balance(rate, periods, principal, paid) {
  if (paid >= periods) return 0;
  if (rate === 0) return principal * (1 - paid / periods);
  return principal * (1 + rate) ** paid - pmt(rate, periods, principal) * (((1 + rate) ** paid - 1) / rate);
}

// Yearly cash flows; sale at the end of the last year, priced on the next year's income.
export function holdFlows(equity, noi, growth, debt, exitCap, sellCost, owed, years) {
  if (!Number.isInteger(years) || years < 1 || years > 50 || !(exitCap > 0)) return null;
  const flows = [-equity];
  for (let year = 1; year <= years; year += 1) flows.push(noi * (1 + growth) ** (year - 1) - debt);
  flows[years] += ((noi * (1 + growth) ** years) / exitCap) * (1 - sellCost) - owed;
  return flows;
}

export function irrOf(flows) {
  if (!flows || !(flows[0] < 0)) return NaN;
  const value = (rate) => flows.reduce((sum, flow, year) => sum + flow / (1 + rate) ** year, 0);
  let low = -0.99;
  let high = 10;
  if (!(value(low) > 0) || !(value(high) < 0)) return NaN;
  for (let step = 0; step < 200; step += 1) {
    const middle = (low + high) / 2;
    if (value(middle) > 0) low = middle; else high = middle;
  }
  return (low + high) / 2;
}

const FUNCTIONS = {
  pmt: [3, pmt],
  balance: [4, balance],
  sqrt: [1, Math.sqrt],
  irr: [8, (...args) => irrOf(holdFlows(...args))],
  multiple: [8, (...args) => {
    const flows = holdFlows(...args);
    return flows && flows[0] < 0 ? flows.slice(1).reduce((a, b) => a + b, 0) / -flows[0] : NaN;
  }],
};

export function evaluate(formula, values) {
  const tokens = formula.match(/\d+(?:\.\d+)?|[A-Za-z_]\w*|\S/g) || [];
  let at = 0;
  const take = (token) => { need(tokens[at] === token, `Expected ${token} in formula`); at += 1; };
  function sum() {
    let left = product();
    while (tokens[at] === '+' || tokens[at] === '-') { const op = tokens[at++]; const right = product(); left = op === '+' ? left + right : left - right; }
    return left;
  }
  function product() {
    let left = unary();
    while (tokens[at] === '*' || tokens[at] === '/') { const op = tokens[at++]; const right = unary(); left = op === '*' ? left * right : left / right; }
    return left;
  }
  function unary() {
    if (tokens[at] === '-') { at += 1; return -unary(); }
    const base = atom();
    if (tokens[at] === '^') { at += 1; return base ** unary(); }
    return base;
  }
  function atom() {
    const token = tokens[at++];
    need(token !== undefined, 'Formula ended early');
    if (token === '(') { const inside = sum(); take(')'); return inside; }
    if (/^\d/.test(token)) return Number(token);
    need(/^[A-Za-z_]/.test(token), `Unexpected ${token} in formula`);
    if (tokens[at] === '(') {
      need(Object.hasOwn(FUNCTIONS, token), `Unknown function ${token}`);
      const [count, run] = FUNCTIONS[token];
      at += 1;
      const args = [sum()];
      while (tokens[at] === ',') { at += 1; args.push(sum()); }
      take(')');
      need(args.length === count, `${token} needs ${count} values`);
      return run(...args);
    }
    need(Object.hasOwn(values, token), `Unknown input ${token}`);
    return values[token];
  }
  const result = sum();
  need(at === tokens.length, 'Unexpected text after formula');
  return result;
}

export function format(value, unit) {
  if (!Number.isFinite(value)) return 'Not available with these numbers';
  const text = (digits) => new Intl.NumberFormat('en-US', { maximumFractionDigits: digits }).format(value);
  if (unit === '$') return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: Math.abs(value) < 1000 ? 2 : 0 }).format(value);
  if (unit === '%') return `${text(2)}%`;
  if (unit === 'x') return `${text(2)}x`;
  return `${text(Math.abs(value) < 1 ? 4 : 2)} ${unit}`;
}
