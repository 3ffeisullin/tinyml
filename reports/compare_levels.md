# Headband levels vs Sleep-EDF Wake (153 nights, board rate 242.1 Hz modelled)

Calibrated with per-band factors {'delta': 1.12, 'theta': 1.14, 'alpha': 1.14, 'sigma': 1.15, 'beta': 1.17, 'gamma': 1.06}; windows over 200 µV p-p dropped.

| Level | Sleep-EDF Wake 10th / 50th / 90th | open-A | closed-A | open-B | closed-B | base-1 | recov-1 | recov-2 | final |
|---|---|---|---|---|---|---|---|---|---|
| amp_delta | 5.05 / 11.8 / 25.7 | 7.04 (24th) | 22.9 (85th) | 11.5 (49th) | 23.5 (86th) | 7.51 (27th) | 10.7 (45th) | 16.5 (68th) | 9.45 (39th) |
| amp_theta | 2.5 / 4.68 / 8.48 | 3.55 (27th) | 8.07 (88th) | 4.06 (37th) | 8.58 (90th) | 4.1 (38th) | 4.79 (52th) | 6.36 (75th) | 4.48 (46th) |
| amp_alpha | 1.64 / 3.01 / 5.41 | 3.18 (55th) | 6.63 (96th) | 2.99 (50th) | 7.35 (97th) | 3.41 (61th) | 4.11 (75th) | 4.68 (83th) | 3.9 (72th) |
| amp_sigma | 1.38 / 2.59 / 4.95 | 3.34 (69th) | 3.72 (77th) | 2.67 (52th) | 4.01 (81th) | 3.08 (64th) | 3.28 (68th) | 3.94 (80th) | 3.37 (70th) |
| amp_beta | 2.22 / 4.4 / 9.26 | 4.63 (54th) | 5.04 (60th) | 4.63 (54th) | 5.49 (66th) | 4.76 (56th) | 6.6 (76th) | 5.73 (68th) | 5.38 (64th) |
| amp_gamma | 1.35 / 3.37 / 8.33 | 2.29 (30th) | 2.71 (38th) | 2.29 (30th) | 2.57 (35th) | 2.44 (33th) | 4.77 (69th) | 3.31 (49th) | 2.95 (43th) |
| rel_delta | 0.342 / 0.64 / 0.843 | 0.431 (19th) | 0.748 (71th) | 0.652 (52th) | 0.696 (60th) | 0.468 (24th) | 0.501 (28th) | 0.66 (54th) | 0.512 (30th) |
| rel_theta | 0.0635 / 0.104 / 0.189 | 0.119 (64th) | 0.0978 (43th) | 0.101 (46th) | 0.106 (52th) | 0.143 (79th) | 0.114 (59th) | 0.109 (54th) | 0.13 (72th) |
| rel_alpha | 0.02 / 0.0498 / 0.146 | 0.107 (83th) | 0.0822 (75th) | 0.0554 (56th) | 0.118 (85th) | 0.107 (83th) | 0.0944 (80th) | 0.0705 (69th) | 0.0966 (80th) |
| rel_sigma | 0.0157 / 0.0423 / 0.0881 | 0.131 (99th) | 0.03 (32th) | 0.0539 (64th) | 0.0265 (27th) | 0.0838 (88th) | 0.0617 (72th) | 0.0519 (62th) | 0.0772 (84th) |
| rel_beta | 0.0402 / 0.125 / 0.291 | 0.212 (77th) | 0.0425 (11th) | 0.137 (55th) | 0.0537 (17th) | 0.198 (73th) | 0.229 (80th) | 0.109 (43th) | 0.184 (70th) |
| rel_gamma | 0.0191 / 0.0732 / 0.239 | 0.0501 (36th) | 0.0142 (6th) | 0.0361 (25th) | 0.0113 (3th) | 0.0554 (39th) | 0.112 (67th) | 0.0353 (24th) | 0.0578 (41th) |
| ptp_max | 63.4 / 147 / 263 | 648 (100th) | 393 (100th) | 494 (100th) | 189 (69th) | 2.29e+03 (100th) | 2.04e+03 (100th) | 3.49e+03 (100th) | 745 (100th) |

Blocks: open-A = person_alpha_2026-12-08.txt 8-44 s (18/36 windows); closed-A = person_alpha_2026-12-08.txt 51-87 s (24/36 windows); open-B = person_alpha_2026-12-08.txt 95-131 s (24/36 windows); closed-B = person_alpha_2026-12-08.txt 138-174 s (36/36 windows); base-1 = person_sq2_2026-12-08.txt 218-289 s (35/72 windows); recov-1 = person_sq2_2026-12-08.txt 384-439 s (21/56 windows); recov-2 = person_sq2_2026-12-08.txt 543-607 s (29/65 windows); final = person_sq2_2026-12-08.txt 777-918 s (64/142 windows)

Other stages, 50th percentile: N1: amp_delta 6.83, amp_alpha 2.17, rel_alpha 0.0707; N2: amp_delta 10.8, amp_alpha 2.29, rel_alpha 0.0446; N3: amp_delta 23.3, amp_alpha 2.96, rel_alpha 0.0203; REM: amp_delta 7.1, amp_alpha 1.95, rel_alpha 0.0591

## Verdict (12-08, Farid on the AD8232 headband: blue LA Fp1, black RA right mastoid, red RL left mastoid)

Eyes-open blocks: open-A, open-B (alpha test), base-1, recov-1, recov-2, final (signal-quality checks, still, eyes open).
Sleep-EDF Wake is Fpz-Cz, in bed, eyes open or closed, so it is a reference range, not an exact target.

1. **Relative band powers inside Sleep-EDF Wake 10th-90th: PASS, 35 of 36** eyes-open values (6 blocks x 6 bands).
   The one outside: open-A relative sigma 0.131 (99th). Eyes closed: relative gamma 3rd-6th percentile, as expected
   (less muscle activity with the eyes closed).
2. **Absolute amplitudes within ~2x of the Wake median: PASS, all 36.** Eyes open vs Wake median: delta 7.0-16.5 vs
   11.8 uV (0.6-1.4x), theta 3.6-6.4 vs 4.7, alpha 3.0-4.7 vs 3.0 (1.0-1.6x), sigma 2.7-3.9 vs 2.6, beta 4.6-6.6 vs
   4.4, gamma 2.3-4.8 vs 3.4.
3. **Eyes-closed alpha above eyes-open: PASS.** 6.63 vs 3.18 uV (2.1x) and 7.35 vs 2.99 uV (2.5x); eyes-closed alpha
   sits at the 96th-97th percentile of Sleep-EDF Wake, eyes-open alpha at the 50th-55th.

Not a criterion: peak-to-peak. Even with blink windows dropped from the band levels, every block's maximum includes
blinks or lead events (Sleep-EDF Wake max p-p median 147 uV). The headband sees blinks much larger than Fpz-Cz does:
an absolute-uV rule such as A2's 55 uV slow-wave threshold needs a montage factor from an overnight recording.
Eyes-closed delta (23 uV, 85th) is raised by slow eye drift.
