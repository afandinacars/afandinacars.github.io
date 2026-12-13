"""Public copy only: empty the bodies of admin-only functions (editor, car manager, plate blur,
publishing, settings). Visitors never reach them, and they are ~70 KB of the page script.
Safe by design: the result is syntax-checked with node; if node is missing or the check fails,
the page is left exactly as it was."""
import os, re, shutil, subprocess, sys, tempfile

ADMIN_FUNCS = ['renderCalc', 'syncModeLock', 'buildDoc', 'carAssetIds', 'photoIds', 'dropAssets', 'pendingUi',
               'afterEncJob', 'rememberMgr', 'reopenMgr', 'publishNow', 'renderPhotos', 'drawBlur', 'pixelate',
               'openBlur', 'shrink', 'findPlates', 'plateRects', 'smartBlur', 'renderReport', 'canonColor',
               'cleanModel', 'openEditor', 'reviewsSettings', 'newOrderCode', 'ordersSettings', 'backupSettings',
               'carManagerSection', 'encarSettings', 'trackingSettings', 'openManager']

REGEX_PREV = set('(,=:[!&|?{};+-*%<>~^')


def _body_end(js, i):
    """js[i] == '{'; return index just past the matching '}' (skips strings, templates, comments, regex)."""
    depth = 0
    stack = []  # template nesting: depth at which a ${ was opened
    n = len(js)
    prev = '{'
    while i < n:
        ch = js[i]
        if ch in '"\'':
            q = ch; i += 1
            while i < n and js[i] != q:
                i += 2 if js[i] == '\\' else 1
            i += 1; prev = q; continue
        if ch == '`' or (ch == '}' and stack and stack[-1] == depth):
            if ch == '}':
                stack.pop()
            i += 1
            while i < n and js[i] != '`':
                if js[i] == '\\':
                    i += 2; continue
                if js.startswith('${', i):
                    stack.append(depth); i += 2; break
                i += 1
            else:
                i += 1; prev = '`'; continue
            if i < n and js[i - 1] == '{' and js[i - 2] == '$':
                prev = '{'; continue
            i += 1; prev = '`'; continue
        if js.startswith('//', i):
            j = js.find('\n', i); i = n if j < 0 else j; continue
        if js.startswith('/*', i):
            j = js.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if ch == '/':
            k = len(js[:i].rstrip())
            word = re.search(r'(\w+)$', js[:k])
            if (k and js[k - 1] in REGEX_PREV) or (word and word.group(1) in ('return', 'typeof', 'case', 'of', 'in')):
                i += 1; cls = False
                while i < n:
                    c = js[i]
                    if c == '\\':
                        i += 2; continue
                    if c == '[':
                        cls = True
                    elif c == ']':
                        cls = False
                    elif c == '/' and not cls:
                        break
                    elif c == '\n':
                        break
                    i += 1
                i += 1
                while i < n and js[i].isalpha():
                    i += 1
                prev = '/'; continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return i + 1
        if not ch.isspace():
            prev = ch
        i += 1
    return -1


def strip(js):
    out = js
    done = []
    for name in ADMIN_FUNCS:
        m = re.search(r'((?:async )?function ' + name + r'\([^)]*\))\s*\{', out)
        if not m:
            continue
        start = m.end() - 1
        end = _body_end(out, start)
        if end < 0:
            return js, []
        out = out[:start] + '{}' + out[end:]
        done.append(name)
    return out, done


def node_ok(js):
    node = shutil.which('node')
    if not node:
        return False
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(js); p = f.name
    try:
        return subprocess.run([node, '--check', p], capture_output=True, timeout=60).returncode == 0
    finally:
        os.unlink(p)


def strip_admin(html):
    m = re.search(r'(<script id="main">)(.*?)(</script>)', html, re.S)
    if not m:
        return html
    js = m.group(2)
    new, done = strip(js)
    if not done or not node_ok(new):
        print('WARN: strip_admin: kept the full script (no node or check failed)', file=sys.stderr)
        return html
    print('strip_admin: %d admin functions emptied, %d KB saved' % (len(done), (len(js) - len(new)) // 1024), file=sys.stderr)
    return html[:m.start(2)] + new + html[m.end(2):]
