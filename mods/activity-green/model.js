export const ACTIVITY_KEY = 'neon.activity.v1';

export function focusedActivity(publication, on, focus, terminals) {
  const address = focus?.shown ?? focus?.terminal;
  if (!on || publication?.machine !== on || typeof address !== 'string' || !address.startsWith(`${on}/`)) return null;
  const terminal = terminals.find(t => t.address === address && t.state === 'live');
  const record = publication.sessions?.[address];
  if (!terminal || !record || !Array.isArray(record.pids)) return null;
  const pids = [...new Set([terminal.foreground?.pid, terminal.pid].filter(pid => Number.isInteger(pid) && pid > 0 && pid <= 2147483647))];
  return pids.length > 0 && pids.length === record.pids.length && pids.every((pid, i) => pid === record.pids[i]) ? record : null;
}
