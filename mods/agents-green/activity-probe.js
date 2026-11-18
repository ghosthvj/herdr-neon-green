// Read-only projection of Gentle Shell desktop activity; never return snapshots.
const allowedSteps = new Set(['', 'queued', 'starting', 'running', 'waiting', 'writing', 'responded',
  'read', 'grep', 'find', 'ls', 'bash', 'edit', 'write', 'web_search', 'fetch_content',
  'codegraph', 'codemode', 'todo', 'subagent_run', 'subagent_status']);
const scanLimit = 'Subagent scan limit reached';
export const ACTIVITY_KEY = 'neon.activity.v1';

export const PROGRAM = String.raw`import os, stat, json, re, sys, time, unicodedata
from contextlib import ExitStack, contextmanager
mode = sys.argv[1] if len(sys.argv) >= 2 else ''
multi = mode == 'sessions'
details = mode in ('details', 'sessions')
cards = json.loads(sys.argv[2]) if details and len(sys.argv) == 3 else None
active_states = ('queued', 'running', 'waiting')
allowed_steps = set(${JSON.stringify([...allowedSteps])})

class ScanLimit(Exception):
    pass

def clean(value, limit):
    if not isinstance(value, str):
        return ''
    value = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', value)
    return ''.join(c for c in value if unicodedata.category(c)[0] != 'C').strip()[:limit]
uid = os.geteuid()
root = "/tmp/herdr-neon-green-probe-" + str(uid)
flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC

def checked(fd, directory, private=True, limit=65536):
    s = os.fstat(fd)
    if s.st_uid != uid or s.st_mode & (0o077 if private else 0o022) or (directory and not stat.S_ISDIR(s.st_mode)) or (not directory and (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > limit)):
        raise ValueError()
    return s

@contextmanager
def directory(name, parent=None, private=True):
    fd = os.open(name, flags | os.O_DIRECTORY, dir_fd=parent)
    try:
        checked(fd, True, private)
        yield fd
    finally:
        os.close(fd)

@contextmanager
def open_root(path):
    # Walk components without following symlinks. Only the final root must be user-owned.
    if not path.startswith('/') or path == '/':
        raise ValueError()
    fd = os.open('/', flags | os.O_DIRECTORY)
    try:
        for part in path[1:].split('/'):
            if part in ('', '.', '..'):
                raise ValueError()
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        checked(fd, True, private=not multi)
        yield fd
    finally:
        os.close(fd)

def read_private(parent, name, limit=65536):
    fd = os.open(name, flags | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, 'rb') as file:
        stamp = checked(fd, False, limit=limit).st_mtime
        raw = file.read(limit + 1)
    if len(raw) > limit:
        raise ValueError()
    return json.loads(raw), stamp

def match_terminal(identity):
    ancestors = identity.get('ancestors') or []
    chain = [identity['pid'], identity.get('ppid'), *ancestors[:64]]
    ranked = []
    for index, pids in enumerate(cards):
        distance = next((i for i, pid in enumerate(chain) if type(pid) is int and pid in pids), None)
        if distance is not None:
            ranked.append((distance, index))
    ranked.sort()
    if not ranked or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
        return None
    return ranked[0][1]

def custom_roots(home):
    try:
        with open_root(home) as base, directory('.config', base, private=False) as config, directory('herdr-app', config, private=False) as app:
            fd = os.open('gentle-shell-roots.json', flags | os.O_NONBLOCK, dir_fd=app)
            with os.fdopen(fd, 'rb') as file:
                checked(fd, False, private=False)
                raw = file.read(65537)
            if len(raw) > 65536:
                return []
            entries = json.loads(raw)
            if isinstance(entries, dict):
                entries = entries.get('roots')
            return entries[:8] if isinstance(entries, list) else []
    except (OSError, ValueError, TypeError, RecursionError):
        return []

def agent_roots():
    if not multi:
        return [root]
    home = os.path.expanduser('~').rstrip('/')
    roots = [root, os.path.join(home, '.gentle-shell', 'agent'), os.path.join(home, '.pi', 'agent')]
    for path in [os.environ.get('GENTLE_PI_AGENT_HOME'), os.environ.get('PI_CODING_AGENT_DIR'), *custom_roots(home)]:
        if not isinstance(path, str) or len(path) > 4096:
            continue
        if path.startswith('~/'):
            path = home + path[1:]
        path = path.rstrip('/')
        if path.startswith(home + '/') and not any(part in ('', '.', '..') for part in path[1:].split('/')):
            roots.append(path)
    return list(dict.fromkeys(roots))[:8]

def session_entry(path, desktop, sessions, name):
    if not name.endswith('.json') or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', name[:-5]):
        raise ValueError()
    data, stamp = read_private(sessions, name, 1048576 if multi else 65536)
    identity = data['identity']
    pid = identity['pid']
    if data['schema'] != 'gentle-shell.desktop-feed/v1' or identity['agentDir'] != path or type(pid) is not int or not 1 <= pid <= 2147483647:
        raise ValueError()
    try:
        with directory('inbox', desktop, private=not multi) as inbox, directory(name[:-5], inbox) as session:
            marker, owner_stamp = read_private(session, '.owner')
        if type(marker.get('pid')) is not int or marker['pid'] != pid:
            return None
        proc = '/proc/' + str(pid)
        if os.stat(proc).st_uid != uid:
            return None
        os.kill(pid, 0)
        with open(proc + '/stat', 'rb') as file:
            proc_stat = file.read(4097)
        if len(proc_stat) > 4096:
            raise ValueError()
        # Field 22 follows the parenthesized comm, which may contain spaces or ')'.
        start_ticks = int(proc_stat.rsplit(b')', 1)[1].split()[19])
        start = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME) + start_ticks / os.sysconf('SC_CLK_TCK')
        if start > min(owner_stamp, stamp) + 0.2:
            return None
    except (ProcessLookupError, FileNotFoundError):
        return None
    return identity, data

def read_sessions(path):
    with ExitStack() as stack:
        try:
            base = stack.enter_context(open_root(path))
            desktop = stack.enter_context(directory('desktop', base, private=not multi))
            sessions = stack.enter_context(directory('sessions', desktop))
        except FileNotFoundError:
            return
        names = []
        with os.scandir(sessions) as entries:
            for entry in entries:
                names.append(entry.name)
                if len(names) > 64:
                    raise ScanLimit()
        for name in sorted(names):
            try:
                entry = session_entry(path, desktop, sessions, name)
                if entry is not None:
                    yield entry
            except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, RecursionError):
                if not multi:
                    raise

def context_of(data):
    todo = (data.get('todo') or {}).get('progress') or {}
    jobs = data.get('jobs') or {}
    question = (data.get('pendingQuestion') or {}).get('kind')
    bounded = lambda value: min(10000, value) if type(value) is int and value >= 0 else 0
    total = bounded(todo.get('total'))
    return {
        'attention': 'approval' if question == 'consent' else 'question' if question in ('choice', 'questionnaire', 'prompt') else None,
        'todos': {'done': min(total, bounded(todo.get('done'))), 'total': total},
        'jobs': {key: min(10000, len(jobs[key])) if isinstance(jobs.get(key), list) else 0 for key in ('running', 'recent')},
    }

def project(data, terminal):
    agents = data.get('agents', {}) if multi else data['agents']
    if multi and agents is None:
        agents = {'active': 0, 'items': []}
    count = agents['active']
    if type(count) is not int or not 0 <= count <= 1000000:
        raise ValueError()
    if not details:
        return 'active:' + str(count)
    items = []
    for item in agents['items']:
        if item['state'] not in active_states:
            continue
        step = clean(item['step'], 160)
        # The upstream step may also be an error or question, not just a tool name.
        if multi and step not in allowed_steps:
            step = ''
        items.append({'name': clean(item['name'], 64), 'state': item['state'], 'step': step})
        if len(items) == 16:
            break
    reply = {'active': count, 'items': items}
    if terminal is not None:
        reply['terminal'] = terminal
    if multi:
        reply['context'] = context_of(data)
    return reply

def main():
    if (multi or cards is not None) and (not isinstance(cards, list) or not 1 <= len(cards) <= 32 or any(
        not isinstance(pids, list) or not 1 <= len(pids) <= 2 or any(type(p) is not int or not 1 <= p <= 2147483647 for p in pids) for pids in cards
    )):
        return 'error'
    live = []
    matched = {}
    collisions = set()
    for path in agent_roots():
        try:
            for identity, data in read_sessions(path):
                terminal = match_terminal(identity) if cards is not None else None
                if multi:
                    if terminal is None:
                        continue
                    if terminal in matched:
                        collisions.add(terminal)
                        continue
                    # Reserve the card before looking at the feed's optional payload.
                    matched[terminal] = None
                    try:
                        matched[terminal] = project(data, terminal)
                    except (ValueError, KeyError, IndexError, AttributeError, TypeError):
                        pass
                    continue
                item = None if cards is not None and terminal is None else project(data, terminal)
                live.append('unmatched' if item is None else json.dumps(item, ensure_ascii=False) if details else item)
                if len(live) > 1:
                    return 'ambiguous'
        except ScanLimit:
            return 'scan-limit' if multi else 'error'
        except (OSError, ValueError):
            if not multi:
                raise
    if multi:
        return json.dumps([matched[k] for k in sorted(matched) if k not in collisions and matched[k] is not None], ensure_ascii=False)
    return live[0] if live else 'no-feed'

try:
    print(main())
except Exception:
    print('error')
`;

const activeStates = new Set(['queued', 'running', 'waiting']);
const plainText = (value, limit) => typeof value === 'string' && value.length <= limit * 2 &&
  Array.from(value).length <= limit && !/\p{C}/u.test(value);

const count = value => Number.isInteger(value) && value >= 0 && value <= 10000;
const exact = (record, keys) => record && typeof record === 'object' && !Array.isArray(record) &&
  Object.keys(record).length === keys.length && keys.every(key => Object.hasOwn(record, key));

function validContext(context) {
  return exact(context, ['attention', 'todos', 'jobs']) && [null, 'question', 'approval'].includes(context.attention) &&
    exact(context.todos, ['done', 'total']) && count(context.todos.done) && count(context.todos.total) && context.todos.done <= context.todos.total &&
    exact(context.jobs, ['running', 'recent']) && count(context.jobs.running) && count(context.jobs.recent);
}

function validDetails(data, cards, multi = false) {
  const hasContext = multi && data && Object.hasOwn(data, 'context');
  return data && Object.keys(data).length === (cards ? 3 : 2) + Number(Boolean(hasContext)) &&
    (!hasContext || validContext(data.context)) &&
    (!cards || (Number.isInteger(data.terminal) && data.terminal >= 0 && data.terminal < cards.length)) &&
    Number.isInteger(data.active) && data.active >= 0 && data.active <= 1000000 &&
    Array.isArray(data.items) && data.items.length <= Math.min(data.active, 16) &&
    data.items.every(item => item && Object.keys(item).length === 3 && plainText(item.name, 64) && activeStates.has(item.state) &&
      plainText(item.step, 160) && (!multi || allowedSteps.has(item.step)));
}

function parseDetails(output, cards, multi) {
  if (output.length > (multi ? 256000 : 16000)) return 'Bad reply';
  try {
    const data = JSON.parse(output);
    if (!multi) return validDetails(data, cards) ? data : 'Bad reply';
    if (!Array.isArray(data) || data.length > cards.length || !data.every(item => validDetails(item, cards, true)) ||
        new Set(data.map(item => item.terminal)).size !== data.length) return 'Bad reply';
    return data;
  } catch { return 'Bad reply'; }
}

export async function probe(exec, on, details = false, cards, multi = false) {
  if (!on) return 'Remote required';
  try {
    const args = ['-I', '-c', PROGRAM];
    if (details) args.push(multi ? 'sessions' : 'details');
    if (cards) args.push(JSON.stringify(cards.map(([, pids]) => pids)));
    const result = await exec('/usr/bin/python3', args, { on });
    if (typeof result?.code !== 'number') return 'Bad reply';
    if (result.code !== 0) return 'Command failed';
    if (typeof result.stdout !== 'string') return 'Bad reply';
    const output = result.stdout.trim();
    if (output === 'no-feed') return 'No feed';
    if (output === 'ambiguous') return 'Multiple feeds';
    if (output === 'error') return 'Feed rejected';
    if (multi && output === 'scan-limit') return scanLimit;
    if (cards && output === 'unmatched') return 'No matching terminal';
    if (details) return parseDetails(output, cards, multi);
    if (/^active:(0|[1-9]\d{0,5}|1000000)$/.test(output)) return `Active: ${output.slice(7)}`;
    return 'Bad reply';
  } catch {
    if (cards) return 'Remote error'; // Automatic refresh never retries within a tick.
    // Check the same route without reading any files or exposing errors.
    try {
      const control = await exec('/usr/bin/python3', ['-I', '-c', 'print("probe-ok")'], { on });
      if (control?.code === 0 && typeof control.stdout === 'string' && control.stdout.trim() === 'probe-ok') return 'Reader blocked';
    } catch { /* Never expose remote output or errors. */ }
    return 'Remote error';
  }
}


const validPid = pid => Number.isInteger(pid) && pid > 0 && pid <= 2147483647;

export function autoTargets(on, agents, terminals) {
  if (!on) return null;
  const addresses = new Set(agents.filter(a => a.address?.startsWith(`${on}/`)).map(a => a.address));
  const cards = [];
  for (const t of terminals) {
    if (t.state !== 'live' || !addresses.has(t.address)) continue;
    const pids = [...new Set([t.foreground?.pid, t.pid].filter(validPid))];
    if (pids.length) cards.push([t.address, pids]);
    if (cards.length > 32) return { on, limit: true };
  }
  return cards.length ? { on, cards } : null;
}

export function syncActivityTarget(state, target) {
  const key = JSON.stringify(target);
  if (state.key === key) return false;
  const wasVisible = state.result !== undefined || state.message !== undefined;
  state.key = key;
  state.generation = (state.generation ?? 0) + 1;
  state.result = state.message = undefined;
  return wasVisible;
}

export async function refreshActivity(state, getTarget, exec) {
  const target = getTarget();
  const cleared = syncActivityTarget(state, target);
  if (!target) return cleared;
  if (target.limit) {
    const changed = cleared || state.message !== scanLimit;
    state.message = scanLimit;
    return changed;
  }
  if (state.pending) return cleared;
  const generation = state.generation;
  state.pending = true;
  try {
    const reading = await probe(exec, target.on, true, target.cards, true);
    const clearedOnReply = syncActivityTarget(state, getTarget());
    if (state.generation !== generation) return cleared || clearedOnReply;
    const result = Array.isArray(reading) && reading.length ? Object.fromEntries(reading.map(item => [target.cards[item.terminal][0], item])) : undefined;
    const message = Array.isArray(reading) || reading === 'No feed' ? undefined : reading;
    const changed = cleared || JSON.stringify(state.result) !== JSON.stringify(result) || state.message !== message;
    state.result = result;
    state.message = message;
    return changed;
  } finally { state.pending = false; }
}


// Herdr persists shared values. Keep only counters, static tags and built-in names.
const publicNames = new Set(['gentle-ai-explore', 'gentle-ai-worker', 'gentle-ai-verify']);

export function publishActivity(state, target, read, write) {
  const sessions = Object.fromEntries((target?.cards ?? []).flatMap(([address, pids]) => {
    const record = state.key === JSON.stringify(target) ? state.result?.[address] : null;
    if (!record) return [];
    const items = record.items.map(({ name, state, step }) => ({ name: publicNames.has(name) ? name : 'Subagent', state, step }));
    return [[address, { pids, active: record.active, items, ...record.context }]];
  }));
  const value = Object.keys(sessions).length ? { machine: target.on, sessions } : null;
  if (JSON.stringify(read(ACTIVITY_KEY) ?? null) !== JSON.stringify(value)) write(ACTIVITY_KEY, value);
}
