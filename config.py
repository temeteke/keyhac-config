import ctypes
import datetime
import itertools
import string
import threading
import time

from keyhac import (
    ApplicationsSource, BrowserTabsSource, Candidate, CandidateSource,
    ChooserPage, ClipboardHistorySource, ClipboardToolsSource, DateTimeSnippet,
    InputText, KeyBindingsSource, ShowCandidates, ShowClipboardTools, SnippetsSource,
)


def indent_clipboard(text):
    return ''.join('    ' + line if line.strip() else line
                   for line in text.splitlines(keepends=True))


def unindent_clipboard(text):
    def unindent(line):
        for _ in range(4):
            if line.startswith('\t'):
                return line[1:]
            if not line.startswith(' '):
                break
            line = line[1:]
        return line

    return ''.join(unindent(line) for line in text.splitlines(keepends=True))


def monitor_position(monitors, index, x, y):
    """左端、上端の順に並べた移動先で、元の画面内の相対位置を保つ。"""
    if not monitors:
        return None
    target = sorted(monitors)[index % len(monitors)]
    for left, top, right, bottom in monitors:
        if left <= x < right and top <= y < bottom:
            if target == (left, top, right, bottom):
                return None
            tx, ty, tr, tb = target
            return (tx + (x - left) * (tr - tx) // (right - left),
                    ty + (y - top) * (tb - ty) // (bottom - top))
    return None


def move_to_monitor(index):
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    monitors = []

    # 接続変更や配置変更を反映するため、操作ごとに画面全体の矩形を取得する。
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                        ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    def collect(monitor, dc, rect, data):
        r = rect.contents
        monitors.append((r.left, r.top, r.right, r.bottom))
        return True

    point = wintypes.POINT()
    if not user32.EnumDisplayMonitors(None, None, collect, 0):
        return
    if not user32.GetCursorPos(ctypes.byref(point)):
        return
    position = monitor_position(monitors, index, point.x, point.y)
    if position is not None:
        user32.SetCursorPos(*position)


def configure_candidates(keymap, keytable):
    class Settings(CandidateSource):
        name = 'Keyhac'

        def candidates(self):
            return [
                Candidate(icon='✎', display='config.py を編集', payload=keymap.edit_config),
                Candidate(icon='↻', display='設定を再読み込み', payload=keymap.reload_config),
            ]

        def on_chosen(self, candidate, modifier_flags):
            candidate.payload()

    class OpenWindows(CandidateSource):
        name = 'Window'

        def candidates(self):
            return [
                Candidate(icon='▣', display=f'{w.app_name} — {w.title}', payload=w)
                for w in keymap.list_windows() if w.title
            ]

        def on_chosen(self, candidate, modifier_flags):
            candidate.payload.activate()

    settings = Settings()
    clipboard = ClipboardHistorySource()
    tools = ClipboardToolsSource([
        ('>', '引用符を追加', ShowClipboardTools.quote),
        ('→', 'インデントを追加', indent_clipboard),
        ('←', 'インデントを解除', unindent_clipboard),
        ('A', '半角に変換', ShowClipboardTools.to_half_width),
        ('Ａ', '全角に変換', ShowClipboardTools.to_full_width),
    ])
    snippets = SnippetsSource([
        ('日', '今日の日付 YYYY/MM/DD', DateTimeSnippet('%Y/%m/%d')),
        ('時', '現在時刻 HH:MM:SS', DateTimeSnippet('%H:%M:%S')),
        ('日', '日付 YYYYMMDD', DateTimeSnippet('%Y%m%d')),
        ('時', '時刻 HHMMSS', DateTimeSnippet('%H%M%S')),
    ])
    keys = KeyBindingsSource()
    apps = ApplicationsSource()
    windows = OpenWindows()
    tabs = BrowserTabsSource()

    keytable['V'] = ShowCandidates(clipboard)
    keytable['T'] = ShowCandidates(tools)
    keytable['M'] = ShowCandidates(settings)

    # 中央の Paste から開始し、左右キーで検索語を維持したまま切り替える。
    keytable['P'] = ShowCandidates([
        ChooserPage('Run', [settings, keys, apps]),
        ChooserPage('Paste', [clipboard, snippets, tools]),
        ChooserPage('Window', [windows, tabs]),
    ])


def configure(keymap):
    # 標準のモディファイアキーの組み合わせ
    MOD_KEYS = ['A-', 'C-', 'S-', 'W-']
    MOD_KEYS_COMBS = []
    for i in range(len(MOD_KEYS)+1):
        MOD_KEYS_COMBS += [''.join(x) for x in itertools.combinations(MOD_KEYS, i)]

    keys = {
        'F1': [],
        'F2': [],
        'F3': [],
        'F4': [],
        'F5': [],
        'F6': [],
        'F7': [],
        'F8': [],
        'F9': [],
        'F10': [],
        'F11': [],
        'F12': [],
        'Left': [],
        'Up': [],
        'Right': [],
        'Down': [],
        'Space': [],
        'Back': [],
        'Enter': [],
        'Escape': [],
        'Insert': [],
        'Delete': [],
        'Home': [],
        'End': [],
        'PageUp': [],
        'PageDown': [],
    }

    keytable_global = keymap.define_keytable(focus_path_pattern='*')

    # --------------------------------------------------------------------
    # ユーザモディファイアキーの定義

    ## スペース
    keymap.define_modifier('Space', 'User0')
    ## 無変換/変換
    keymap.define_modifier(29, 'LUser1') # 無変換
    keymap.define_modifier(28, 'RUser1') # 変換
    keymap.define_modifier('Colon', 'RUser3')

    # --------------------------------------------------------------------
    # スペース

    # スペース
    keys['Space'].append('U0-B')
    keys['Space'].append('O-Space')
    keys['Space'].append('O-U1-Space')

    # ファンクションキー
    for i, key in enumerate([str(x) for x in range(1, 10)] + ['0', 'Minus', 'Caret'], start=1):
        keys['F' + str(i)].append('U0-' + key)

    # 右手
    keys['Left'    ].append('U0-H')
    keys['Down'    ].append('U0-J')
    keys['Up'      ].append('U0-K')
    keys['Right'   ].append('U0-L')
    keys['Home'    ].append('U0-U')
    keys['End'     ].append('U0-O')
    keys['Enter'   ].append('U0-P')
    keys['Escape'  ].append('U0-Y')
    keys['PageUp'  ].append('U0-OpenBracket')
    keys['PageDown'].append('U0-CloseBracket')

    # 左手
    keys['Up'      ].append('U0-E')
    keys['Left'    ].append('U0-S')
    keys['Down'    ].append('U0-D')
    keys['Right'   ].append('U0-F')
    keys['Home'    ].append('U0-A')
    keys['End'     ].append('U0-G')
    keys['PageUp'  ].append('U0-W')
    keys['PageDown'].append('U0-R')
    keys['Enter'   ].append('U0-T')
    keys['Escape'  ].append('U0-Q')

    # 両手で対称
    keys['Back'  ].append('U0-Tab')
    keys['Delete'].append('U0-Atmark')

    # 矢印キー
    keys['PageUp'  ].append('U0-Up')
    keys['PageDown'].append('U0-Down')
    keys['Home'    ].append('U0-Left')
    keys['End'     ].append('U0-Right')


    # ランチャー(PowerToys Run)
    keytable_global['O-U0-LCtrl'] = 'A-Space'

    # Espanso
    keytable_global['U0-Colon'] = 'A-S-Space'

    # 入力補助
    def timestamp(fmt):
        def send():
            with keymap.get_input_context() as ctx:
                ctx.send_text(datetime.datetime.now().strftime(fmt))
        return send

    keytable_semicolon = keymap.define_keytable(name="日時・括弧 / V 履歴 / T 変換 / M 設定 / P パレット")
    keytable_global['U0-Semicolon'] = keytable_semicolon
    keytable_semicolon['Semicolon'] = timestamp('%Y/%m/%d')
    keytable_semicolon['Colon'] = timestamp('%H:%M:%S')
    keytable_semicolon['J'] = timestamp('%Y%m%d')
    keytable_semicolon['K'] = timestamp('%H%M%S')
    configure_candidates(keymap, keytable_semicolon)

    ## 括弧の入力
    keytable_semicolon['2'] = 'S-2', 'S-2', 'Left'
    keytable_semicolon['7'] = 'S-7', 'S-7', 'Left'
    keytable_semicolon['Atmark'] = 'S-Atmark', 'S-Atmark', 'Left'
    keytable_semicolon['8'] = 'S-8', 'S-9', 'Left'
    keytable_semicolon['9'] = 'S-8', 'S-9', 'Left'
    keytable_semicolon['OpenBracket']  = 'OpenBracket', 'CloseBracket', 'Left'
    keytable_semicolon['CloseBracket'] = 'OpenBracket', 'CloseBracket', 'Left'
    keytable_semicolon['S-OpenBracket']  = 'S-OpenBracket', 'S-CloseBracket', 'Left'
    keytable_semicolon['S-CloseBracket'] = 'S-OpenBracket', 'S-CloseBracket', 'Left'
    keytable_semicolon['Comma']  = 'S-Comma', 'S-Period', 'Left'
    keytable_semicolon['Period'] = 'S-Comma', 'S-Period', 'Left'


    # アプリケーションで上書きされることもあるキー
    keytable_global['U0-Z'] = 'C-Z' # 戻る
    keytable_global['U0-X'] = 'C-W' # 閉じる
    keytable_global['U0-C'] = 'Up', 'End', 'S-Home' # 上の行を選択
    keytable_global['U0-V'] = 'Home', 'S-End', 'S-Right' # 現在の行を選択


    # --------------------------------------------------------------------
    # 無変換/変換

    for mod_key in MOD_KEYS_COMBS:
        # ワンショット
        keytable_global['O-' + mod_key + '(29)'] = mod_key + '(29)'
        keytable_global['O-' + mod_key + '(28)'] = mod_key + '(28)'
        keytable_global['O-' + mod_key + 'U0-(29)'] = mod_key + '(29)'
        keytable_global['O-' + mod_key + 'U0-(28)'] = mod_key + '(28)'

        # 左右逆のモディファイアキーを押していたらShiftにする
        shifted = mod_key if 'S-' in mod_key else mod_key + 'S-'
        ## 左手
        for key in '12345QWERTASDFGZXCVB':
            keytable_global[mod_key + 'RU1-' + key] = shifted + key
        ## 右手
        for key in '67890YUIOPHJKLNM':
            keytable_global[mod_key + 'LU1-' + key] = shifted + key
        for key in ('Minus', 'Caret', 'Yen', 'Atmark', 'OpenBracket', 'Semicolon', 'Colon', 'CloseBracket', 'Comma', 'Period', 'Slash', 'Underscore'):
            keytable_global[mod_key + 'LU1-' + key] = shifted + key

    # 無変換/変換を押していれば削除
    keys['Back'  ].append('RU1-H')
    keys['Delete'].append('RU1-L')

    # 無変換/変換を押していれば大きく移動
    keys['PageDown'].append('RU1-J')
    keys['PageUp'  ].append('RU1-K')

    # 無変換/変換でIMEを切替
    keytable_global['O-(29)'] = lambda: keymap.set_ime_status(False)
    keytable_global['O-(28)'] = lambda: keymap.set_ime_status(True)

    # ターミナルではCtrlの機能が変わるため無変換でショートカットを入力できるようにする アプリケーションによっては上書きする
    keytable_global['LU1-Z'] = 'C-Z'
    keytable_global['LU1-X'] = 'C-X'
    keytable_global['LU1-C'] = 'C-C'
    keytable_global['LU1-V'] = 'C-V'

    # ウィンドウの移動
    keytable_global['LU1-E'] = 'W-Up'
    keytable_global['LU1-S'] = 'W-Left'
    keytable_global['LU1-D'] = 'W-Down'
    keytable_global['LU1-F'] = 'W-Right'
    keytable_global['LU1-C-E'] = 'W-C-A-Up'
    keytable_global['LU1-C-S'] = 'W-C-A-Left'
    keytable_global['LU1-C-D'] = 'W-C-A-Down'
    keytable_global['LU1-C-F'] = 'W-C-A-Right'
    keytable_global['LU1-W'] = 'W-S-Left'
    keytable_global['LU1-R'] = 'W-S-Right'

    # 無変換 + 1〜4 でマウスポインターを移動
    def jump_to_monitor(index):
        move_to_monitor(index)
        # Windows の「Ctrl キーを押すとポインターの位置を表示する」用
        with keymap.get_input_context() as ctx:
            ctx.send_key('Ctrl')

    for index in range(4):
        keytable_global[f'LU1-{index + 1}'] = lambda i=index: jump_to_monitor(i)

    # --------------------------------------------------------------------
    # コロン

    ## ワンショット
    for mod_key in MOD_KEYS_COMBS:
        keytable_global['O-' + mod_key + 'Colon'] = mod_key + 'Colon'

    ## 1段目 USキーボードの配列
    keytable_global['U3-Escape'] = InputText('~')
    for i, text in enumerate('!@#$%^&*(', start=1):
        keytable_global[f'U3-{i}'] = InputText(text)
    keytable_global['U3-0'] = InputText(')')

    ## 2段目
    ### JISキーボードの1段目の記号 Pに割当てはなし
    for i, key in enumerate('QWERTYUIO', start=1):
        keytable_global['U3-' + key] = f'S-{i}'
    ### Tabは独自割当て
    keytable_global['U3-Tab'] = 'Minus'

    ## 3段目 数字
    ### 左Ctrlは0
    keytable_global['D-U3-LCtrl']   = InputText('0') # 押されている間入力する
    keytable_global['D-C-U3-LCtrl'] = InputText('0') # 押されている間入力する
    ### 1-9
    for i, key in enumerate('ASDFGHJKL', start=1):
        keytable_global['U3-' + key] = str(i)
    ### 0
    keytable_global['U3-' + 'Semicolon'] = '0'

    ## 4段目 押しにくい記号
    keytable_global['D-U3-LShift']   = InputText('=') # 押されている間入力する
    keytable_global['D-S-U3-LShift'] = InputText('=') # 押されている間入力する
    keytable_global['U3-Z']          = 'Minus' # IMEオンの時にーを入力できるようにInputTextCommandは使わない
    keytable_global['U3-X']          = InputText('+')
    keytable_global['U3-C']          = InputText('*')
    keytable_global['U3-V']          = 'S-Caret' # IMEオンの時に～を入力できるようにInputTextCommandは使わない
    keytable_global['U3-B']          = InputText('|')
    keytable_global['U3-N']          = InputText('^') # USキーボードの位置から
    keytable_global['U3-M']          = InputText('$') # Vimのことを考えると^の右に$が欲しい
    keytable_global['U3-Comma']      = InputText('{')
    keytable_global['U3-Period']     = InputText('}')

    ## 5段目 押しにくい記号
    keytable_global['O-U3-(29)']  = InputText('`')
    keytable_global['O-U3-Space'] = InputText('_')
    keytable_global['O-U3-(28)']  = InputText('\\')

    # 機能観点

    # テキスト編集
    ## 単語削除
    keytable_global['U0-U1-H'] = 'C-Back'
    keytable_global['U0-U1-L'] = 'C-Delete'
    ## 行頭、行末まで削除
    keytable_global['RU1-U'] = 'S-Home', 'Back'
    keytable_global['RU1-O'] = 'S-End', 'Delete'
    keytable_global['LU1-A'] = 'S-Home', 'Back'
    keytable_global['LU1-G'] = 'S-End', 'Delete'
    ## 行削除
    keytable_global['U1-Tab']    = 'Left', 'Home', 'S-End', 'Delete', 'Delete' # 上の行を削除
    keytable_global['LU1-Atmark'] = 'Home', 'S-End', 'Delete', 'Delete' # 現在の行を削除 左右別に定義必要だった
    keytable_global['RU1-Atmark'] = 'Home', 'S-End', 'Delete', 'Delete' # 現在の行を削除 左右別に定義必要だった
    ## 行連結
    keytable_global['U0-U1-Tab']    = 'Home', 'Back', 'Home'
    keytable_global['U0-U1-Atmark'] = 'End', 'Delete', 'End'

    # --------------------------------------------------------------------
    # F13 / F14 / F15
    KEY_FOOT_LEFT, KEY_FOOT_CENTER, KEY_FOOT_RIGHT = '(124)', '(125)', '(126)'
    keymap.define_modifier(124, 'LUser2')
    keymap.define_modifier(126, 'RUser2')

    # フットスイッチ

    # フットスイッチ内
    keytable_global['O-' + KEY_FOOT_LEFT] = 'Escape'
    keytable_global[KEY_FOOT_CENTER] = 'Space'
    keytable_global['O-' + KEY_FOOT_RIGHT] = 'Enter'
    keytable_global['LU2-' + KEY_FOOT_CENTER] = 'Right'
    keytable_global['RU2-' + KEY_FOOT_CENTER] = 'Left'

    # フットスイッチとキーボード
    # フットスイッチをShiftにする
    for x in string.ascii_uppercase + string.digits:
        keytable_global['U2-' + x] = 'S-' + x
    for x in ('Minus', 'Caret', 'Yen', 'Atmark', 'OpenBracket', 'Plus', 'Colon', 'CloseBracket', 'Comma', 'Period', 'Slash', 'Underscore'):
        keytable_global['U2-' + x] = 'S-' + x

    # フットスイッチとテンキー
    keys['Insert'  ].append('U2-Num0')
    keys['Down'    ].append('U2-Num2')
    keys['Left'    ].append('U2-Num4')
    keys['Space'   ].append('U2-Num5')
    keys['Right'   ].append('U2-Num6')
    keys['Up'      ].append('U2-Num8')
    keys['Delete'  ].append('U2-Decimal')
    keys['Home'    ].append('U2-Divide')
    keys['PageUp'  ].append('U2-Subtract')
    keys['PageDown'].append('U2-Add')
    keys['End'     ].append('U2-Multiply')
    keytable_global['U2-Num1'] = 'Left', 'Down'
    keytable_global['U2-Num3'] = 'Right', 'Down'
    keytable_global['U2-Num7'] = 'Left', 'Up'
    keytable_global['U2-Num9'] = 'Right', 'Up'

    # --------------------------------------------------------------------
    # デフォルトのモディファイアキーと組み合わせて押すキーのマッピング
    for mod_key in MOD_KEYS_COMBS:
        for output_key, input_keys in keys.items():
            for input_key in input_keys:
                tokens = input_key.split('-')
                if tokens[0] in ['D', 'U', 'O']:
                    condition = tokens[0] + '-'
                    input_key = '-'.join(tokens[1:])
                else:
                    condition = ''
                    input_key = '-'.join(tokens)
                keytable_global[condition + mod_key + input_key] = mod_key + output_key

    # アプリケーション別の設定（共通設定より後に定義して上書きする）
    keytable_explorer = keymap.define_keytable(app='explorer')
    keytable_explorer['U0-Z'] = 'A-Up'
    keytable_explorer['U0-X'] = 'C-W'
    keytable_explorer['U0-M'] = 'A-Left'
    keytable_explorer['U0-Comma'] = 'A-Right'
    keytable_explorer['U0-Period'] = 'C-R'
    keytable_explorer['U0-I'] = 'F2'

    keytable_browser = keymap.define_keytable(app='firefox|chrome|msedge')
    keytable_browser['U0-Z'] = 'C-S-T'
    keytable_browser['U0-X'] = 'C-W'
    keytable_browser['U0-C'] = 'C-PageUp'
    keytable_browser['U0-V'] = 'C-PageDown'
    keytable_browser['U0-N'] = 'C-T'
    keytable_browser['U0-M'] = 'A-Left'
    keytable_browser['U0-Comma'] = 'A-Right'
    keytable_browser['U0-Period'] = 'C-R'
    keytable_browser['U0-Slash'] = 'C-L'
    keytable_browser['U0-I'] = 'C-L'

    # mintty と Windows Terminal 共通
    keytable_terminal = keymap.define_keytable(app='mintty|WindowsTerminal')
    keytable_terminal['LU1-C'] = 'C-Insert' # コピー
    keytable_terminal['LU1-V'] = 'S-Insert' # 貼り付け
    keytable_terminal['LU1-A'] = 'C-U'
    keytable_terminal['LU1-G'] = 'C-O'
    keytable_terminal['RU1-U'] = 'C-U'
    keytable_terminal['RU1-O'] = 'C-O'

    keytable_windows_terminal = keymap.define_keytable(app='WindowsTerminal')
    keytable_windows_terminal['U0-Z'] = lambda: None
    keytable_windows_terminal['U0-X'] = 'C-S-W'
    keytable_windows_terminal['U0-C'] = 'C-S-Tab'
    keytable_windows_terminal['U0-V'] = 'C-Tab'
    keytable_windows_terminal['U0-N'] = 'C-S-T' # 新しいタブ
    keytable_windows_terminal['U0-Slash'] = 'C-S-P' # コマンドパレット
    ## 単語削除 C-BackがC-Hになってしまい.inputrcで別々に変更できないため、keyhacで変更する
    for key in ['Back'] + keys['Back']:
        keytable_windows_terminal['C-' + key] = 'C-W'
    keytable_windows_terminal['U0-U1-H'] = 'C-W'

    keytable_vlc = keymap.define_keytable(app='vlc')
    keytable_vlc['U0-Z'] = 'C-J'
    keytable_vlc['U0-C'] = 'C-Left'
    keytable_vlc['U0-V'] = 'C-Right'
    keytable_vlc['U0-M'] = 'OpenBracket'
    keytable_vlc['U0-Comma'] = 'CloseBracket'
    keytable_vlc['U0-Period'] = 'A-C-Left'
    keytable_vlc['U0-Slash'] = 'A-C-Right'

    # VLC：左右ペダルは最初の押下と、その後 0.5 秒ごとのリピートでシーク。
    def bind_seek(pedal, side, arrow):
        last_seek = 0

        def seek():
            nonlocal last_seek
            last_seek = time.monotonic()
            with keymap.get_input_context() as ctx:
                for _ in range(3):
                    ctx.send_key(arrow)

        def repeat():
            if time.monotonic() - last_seek >= 0.5:
                seek()

        keytable_vlc['O-' + pedal] = lambda: None
        keytable_vlc['D-' + pedal] = seek
        keytable_vlc['D-' + side + pedal] = repeat

    bind_seek(KEY_FOOT_LEFT, 'LU2-', 'Left')
    bind_seek(KEY_FOOT_RIGHT, 'RU2-', 'Right')

    # 解放時の修飾キーは押下時と異なることがある。左右のペダルも個別に扱う。
    def bind_release(keytable, key, release, pedal_modifiers):
        for mod in MOD_KEYS_COMBS:
            for space, ime, pedal, colon in itertools.product(
                    ('', 'U0-'), ('', 'U1-'), pedal_modifiers, ('', 'U3-')):
                keytable['U-' + mod + space + ime + pedal + colon + key] = release

    # 中央ペダルと Space+B の長押しが重なっても、最初と最後だけ速度を変える。
    boosting = set()

    def bind_playback(key, trigger):
        timer = None
        window = None

        def down():
            nonlocal timer, window
            if timer is not None:
                return
            window = ctypes.windll.user32.GetForegroundWindow()

            def hold():
                if timer is not pending or not window or window != ctypes.windll.user32.GetForegroundWindow():
                    return
                if not boosting:
                    with keymap.get_input_context() as ctx:
                        for _ in range(10):
                            ctx.send_key('CloseBracket')
                boosting.add(key)

            pending = threading.Timer(0.35, lambda: keymap.call_on_main_thread(hold))
            pending.daemon = True
            timer = pending
            pending.start()

        def up():
            nonlocal timer
            if timer is None:
                # 通常の B は長押し処理を開始していないので、解放を送る。
                if key == 'B':
                    with keymap.get_input_context() as ctx:
                        ctx.send_key('U-B')
                return
            timer.cancel()
            timer = None
            was_holding = key in boosting
            boosting.discard(key)
            if not window or window != ctypes.windll.user32.GetForegroundWindow():
                return
            if was_holding and boosting:
                return
            with keymap.get_input_context() as ctx:
                if was_holding:
                    ctx.send_text('=')
                else:
                    ctx.send_key('Space')

        keytable_vlc['D-' + trigger] = down
        bind_release(keytable_vlc, key, up, ('', 'LU2-', 'RU2-', 'LU2-RU2-'))

    bind_playback(KEY_FOOT_CENTER, KEY_FOOT_CENTER)
    bind_playback('B', 'U0-B')

    keytable_splashtop = keymap.define_keytable(app='strwinclt')
    keytable_splashtop['O-(29)'] = '(29)'
    keytable_splashtop['O-(28)'] = '(28)'

    # ゲームでは Space の押下と解放を送り、単押しによる二重入力を防ぐ。
    keytable_minecraft = keymap.define_keytable(app='javaw', title='Minecraft*')
    keytable_gta5 = keymap.define_keytable(app='GTA5')
    for keytable_game in (keytable_minecraft, keytable_gta5):
        keytable_game['O-Space'] = lambda: None
        keytable_game['D-Space'] = 'D-Space'
        keytable_game['U-Space'] = 'U-Space'

    keytable_gnucash = keymap.define_keytable(app='gnucash')
    keytable_gnucash['C-V'] = 'S-Insert'

    keytable_vsc = keymap.define_keytable(app='Code')
    keytable_vsc['U0-C'] = 'C-S-Tab'
    keytable_vsc['U0-V'] = 'C-Tab'
    keytable_vsc['U0-Slash'] = 'C-S-P' # コマンドパレット

    # ペダルを踏んだアプリからフォーカスが移っても、離した時に入力を解除する。
    held_pedals = {}

    def bind_pedal(keytable, pedal, output, mouse=False, shift=False):
        def send(down):
            with keymap.get_input_context() as ctx:
                if shift and down:
                    ctx.send_key('D-LShift')
                if mouse:
                    ctx.send_mouse_button(output, down=down)
                else:
                    ctx.send_key(('D-' if down else 'U-') + output)
                if shift and not down:
                    ctx.send_key('U-LShift')

        def press():
            if pedal not in held_pedals:
                held_pedals[pedal] = send
                send(True)
            elif not mouse and held_pedals[pedal] is send:
                send(True)

        side = 'LU2-' if pedal == KEY_FOOT_LEFT else 'RU2-'
        keytable['O-' + pedal] = lambda: None
        keytable['D-' + pedal] = press
        keytable['D-' + side + pedal] = press

    def release_pedal(pedal):
        def release():
            send = held_pedals.pop(pedal, None)
            if send:
                send(False)
        return release

    for pedal, opposite in ((KEY_FOOT_LEFT, 'RU2-'), (KEY_FOOT_RIGHT, 'LU2-')):
        bind_release(keytable_global, pedal, release_pedal(pedal), ('', opposite))

    keytable_player = keymap.define_keytable(app='mpc-be64|Whirligig')
    bind_pedal(keytable_player, KEY_FOOT_LEFT, 'Left')
    bind_pedal(keytable_player, KEY_FOOT_RIGHT, 'Right')

    keytable_fusion = keymap.define_keytable(app='Fusion360')
    bind_pedal(keytable_fusion, KEY_FOOT_LEFT, 'middle', mouse=True, shift=True)
    bind_pedal(keytable_fusion, KEY_FOOT_RIGHT, 'middle', mouse=True)

    keytable_cura = keymap.define_keytable(app='UltiMaker-Cura')
    bind_pedal(keytable_cura, KEY_FOOT_LEFT, 'right', mouse=True)
    bind_pedal(keytable_cura, KEY_FOOT_RIGHT, 'middle', mouse=True)

    keytable_prusa = keymap.define_keytable(app='prusa-slicer')
    bind_pedal(keytable_prusa, KEY_FOOT_LEFT, 'left', mouse=True)
    bind_pedal(keytable_prusa, KEY_FOOT_RIGHT, 'middle', mouse=True)
