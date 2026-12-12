# tt

Minimal work log for the terminal. One file, Python stdlib only.

```
$ tt メール返信
on   14:32  メール返信

$ tt off
off  14:32-15:10  38m  メール返信

$ tt ls メール
12-11  09:10-09:22     12m  メール確認
12-11  14:32-15:10     38m  メール返信
-- 2 tasks  50m  avg 25m
```

## Install

```
ln -s "$PWD/tt" ~/.local/bin/tt     # or anywhere on PATH
```

Requires Python 3.8+.

## Usage

| command | what |
|---|---|
| `tt <text>` | start. a running task is closed at the same moment |
| `tt off` | stop. `end` and `stop` work too |
| `tt` | status |
| `tt ls [words]` | list / search. last line is the summary of **all** matches |
| `tt stats [words]` | count and total time per day / week / month / name |
| `tt rm` | delete the latest task. asks first, `-y` skips |
| `tt -w` | watch: keep a big elapsed time on screen (refreshed every second; a bar of blocks as wide as the digits fills once per hour; `q`, `Esc` or `Ctrl-C` quits, the task keeps running). `tt <text> -w` starts and watches |
| `tt -g 25` | set / change the goal of the running task, in minutes (`1h30m` works too, `0` removes). `tt <text> -g 25` starts with one. the full bar is then the goal |
| `tt edit` | open the log in `$EDITOR` |
| `tt -h` | help (`tt -h jp` for Japanese) |

`tt on <text>` (or `tt start <text>`) is the explicit form (needed only if the text begins with a command name).

### Enter a time by hand

```
tt off --at 17:30            # forgot to stop; end at 17:30
tt メール返信 --at 14:00      # forgot to start; began at 14:00
tt rm                         # delete the latest task
tt edit                       # anything else: it is a plain text file
```

Time formats: `HH:MM` (today; yesterday if still ahead), `MM-DD HH:MM`, `YYYY-MM-DD HH:MM`.

### ls

```
tt ls                       # last 10, oldest first (latest at the bottom)
tt ls mail -n 30            # search, show 30 rows
tt ls -s dur                # sort: start (default) | dur | name
tt ls -r                    # newest first
tt ls -s name -r            # reverse
tt ls --today
tt ls --since 12-01 --until 12-10
```

Search is a case-insensitive substring match. The summary line (`N tasks  total  avg`)
covers every match, not only the rows shown.

### stats

```
$ tt stats メール
12-11    1x    30m  ##########
12-10    1x    30m  ##########
12-09    1x  1h00m  ####################
-- 3 tasks  2h00m  avg 40m
```

```
tt stats                    # per day (default)
tt stats -b week            # day | week | month | name
tt stats -b name            # per distinct task text, biggest first
tt stats mail --since 12-01 # same filters as ls
tt stats -s count -n 20     # sort: key | total | count
```

Same search and period options as `ls`. The summary line covers every match.

### Warning

If the running task has been on for more than 3 hours, `tt` and `tt ls` print a
`warn` line to stderr. Change it with `warn_hours` or `TT_WARN_HOURS`.

## Data

`~/.tt.tsv` by default. UTF-8, one task per line, tab separated:

```
2026-12-11T14:32:00	2026-12-11T15:10:00	メール返信
2026-12-11T15:10:00		資料作成          <- empty end = running
```

A task with a goal has a 4th column: the goal in minutes.

Works with `grep`, `awk`, `sort`, and git.

## Config

Optional `~/.ttrc`, one per device:

```
file = ~/Dropbox/codes/tt/tt.tsv
warn_hours = 3

# watch screen (tt -w)
color = cyan
watch_size = 2
bar_blocks = 20
bar_height = 1
```

| key | values |
|---|---|
| `color` (digits and bar) | `default` `white` `gray` `red` `orange` `brown` `yellow` `lime` `green` `teal` `cyan` `sky` `blue` `navy` `purple` `magenta` `pink`, or a 256-color number |
| `watch_size` | 1 small, 2 medium, 3 large. shrinks if the window is too small |
| `bar_blocks` | 1-120. default 12 / 20 / 30 for size 1 / 2 / 3 (5 / 3 / 2 minutes each without a goal). other numbers may widen the digit spacing |
| `bar_height` | 1-5 lines |

`TT_FILE` and `TT_WARN_HOURS` override it. The path is the rest of the line
(spaces are fine, no quotes). The folder must already exist.

To share one log between devices, point each `file` at the same synced file.
Do not write from two devices at once: the sync may create a conflicted copy.

## Test

```
python3 -m unittest discover tests
```
