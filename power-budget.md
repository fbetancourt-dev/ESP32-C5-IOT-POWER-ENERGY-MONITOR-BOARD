# Power Budget

## AC/DC Input

- AC/DC module: Hi-Link HLK-20M12.
- Rated output: 12 VDC, 20 W maximum.
- Ideal maximum 12 V output current: 20 W / 12 V = 1.67 A.
- Recommended preliminary design budget before thermal validation: 70-80% of rating, about 14-16 W.

## Downstream Rails

- 5 V rail: AP63205WU-7 fixed 5 V synchronous buck, 2 A maximum.
- 3.3 V rail: AP63203WU-7 fixed 3.3 V synchronous buck, 2 A maximum.
- Worst-case buck output load if both rails are fully loaded: 5 V * 2 A + 3.3 V * 2 A = 16.6 W.
- At about 90% buck efficiency this draws roughly 18.4 W from the 12 V rail, which is inside the 20 W HLK rating but leaves little thermal and accessory margin.

## Notes Before Manufacturing

- Verify AC fuse type/rating for the target mains voltage, expected fault conditions, and enclosure.
- Verify MOV voltage and energy rating for the target mains region.
- Maintain reinforced-isolation clearance/creepage between AC primary and SELV/DC circuitry.
- Do not use the AC input and the external VIN_12V input at the same time unless an ORing/interlock stage is added.
