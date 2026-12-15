# Shortlist: 40 of 120

Picked from `longlist.csv`. Every contested group is included whole, so `conflicts_with` links resolve.

| | count |
|---|---|
| other | 2 |
| passing_combination | 12 |
| pressing | 9 |
| spatial_run | 7 |
| transition | 10 |
| tier A | 8 |
| tier B | 19 |
| tier C | 13 |
| runnable on StatsBomb events alone | 28 |
| needs tracking | 12 |

## Pressing

| id | tier | data | confidence | contested with |
|---|---|---|---|---|
| `counterpress` | A | events | high | counterpress_recovery, counterpress_aggressive |
| `counterpress_aggressive` | C | events+tracking | low | counterpress, counterpress_recovery |
| `counterpress_recovery` | C | events | high | counterpress, counterpress_aggressive |
| `press_backpass` | B | events | medium |  |
| `press_bad_pass_intercept` | B | events | medium |  |
| `press_fullback` | B | events | medium |  |
| `press_goalkeeper` | B | events | medium |  |
| `press_high_zone` | B | events | medium |  |
| `press_touchline_trap` | B | events+tracking | medium |  |

## Transitions

| id | tier | data | confidence | contested with |
|---|---|---|---|---|
| `counterattack_sb` | A | events | low | counterattack_fifa, fast_break_opta |
| `counterattack_fifa` | C | events+tracking | medium | counterattack_sb, fast_break_opta |
| `fast_break_opta` | C | events | medium | counterattack_sb, counterattack_fifa |
| `high_recovery_wyscout` | C | events | high | high_turnover_opta |
| `high_turnover_opta` | C | events | high | high_recovery_wyscout |
| `regain_box_entry` | B | events | medium |  |
| `regain_shot_10` | B | events | medium |  |
| `regain_vertical_carry` | B | events | medium |  |
| `rest_defence_plus_one` | B | events+tracking | medium |  |
| `transition_foul_stop` | B | events | medium |  |

## Passing combinations

| id | tier | data | confidence | contested with |
|---|---|---|---|---|
| `cross_sb` | A | events | low | cross_wyscout, cross_opta |
| `cutback_sb` | A | events | low | cutback_opta |
| `pass_shot_assist` | A | events | medium |  |
| `switch_sb` | A | events | medium |  |
| `through_ball` | A | events+tracking | low |  |
| `cross_opta` | C | events | medium | cross_sb, cross_wyscout |
| `cross_wyscout` | C | events | medium | cross_sb, cross_opta |
| `cutback_opta` | C | events | medium | cutback_sb |
| `progressive_fbref` | C | events | low | progressive_wyscout |
| `progressive_wyscout` | C | events | high | progressive_fbref |
| `third_man_combination` | B | events | medium |  |
| `wall_pass` | B | events | medium |  |

## Spatial runs

| id | tier | data | confidence | contested with |
|---|---|---|---|---|
| `run_overlap_advance_ball` | C | events+tracking | medium | run_overlap_outside |
| `run_overlap_outside` | C | events+tracking | medium | run_overlap_advance_ball |
| `run_behind_line_level` | B | events+tracking | medium |  |
| `run_check_to_ball` | B | events+tracking | medium |  |
| `run_diagonal_in` | B | events+tracking | medium |  |
| `run_false_nine_drop` | B | events+tracking | medium |  |
| `run_underlap` | B | events+tracking | medium |  |

## Other

| id | tier | data | confidence | contested with |
|---|---|---|---|---|
| `phase_from_corner` | A | events | medium |  |
| `short_corner` | B | events | medium |  |
