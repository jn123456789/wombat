# Risk

Run the game with `uv run main.py` after installing the dependencies from
`pyproject.toml`. The game is local pass-and-play for two to six players.
Use the tabs at the right edge to switch between the troop controls and an
infrastructure view showing player material totals and continent bonuses.
Return to **Troops** to use the game controls.
On the home page, toggle **Blitz Chaos** before choosing the player count
to play with double generated materials and no per-territory
troop limits. Blitz also doubles starting armies, limits infrastructure to
trading posts and workshops, removes aircraft carriers from the troop menu, and
lets same-type troops team up in groups of up to three. Moving or allocating
existing or recovered materials does not double them. All troops can enter ocean territories
in Blitz, but ocean-only troops still cannot enter land.
Between turns, click the next player's popup to continue. The popup also
appears when starting-army placement passes to another player.

## Infrastructure

Blitz Chaos games allow only workshops and trading posts.
Limits apply per territory: one hospital, one trading post, one transportation
post, and three workshops (two in Blitz Chaos). Factories and supply depots
have no fixed limit.

During reinforcement, select an owned territory, open **Infrastructure** and
build a supply depot for 24 materials stored in that territory (8 wood, 8
stone, 8 grain). Each depot
increases that territory's limit for each limited troop type by one; already
unlimited infantry and materials ferries remain unlimited. Multiple depots
stack. Depots remain in the territory when it is captured.

Build a factory for 30 local materials (10 wood, 10 stone, 10 grain). Each
factory produces three bonus materials
per turn, allocated to any owned territories like continent bonuses.
Factories stack and remain with the territory when captured. Their production
is additional to the minimum-income bonus.

Build a hospital for 24 local materials (8 wood, 8 stone, 8 grain). Defending infantry who lose a duel
evacuate instead of being eliminated. When defending infantry retreat or
evacuate from a hospital territory and have no adjacent friendly land
territory, their owner can send them to any other friendly land territory
instead. If none exists, they are lost. Hospitals do not protect attacking
infantry or prevent bomber bonus casualties. Hospitals stay in a captured
territory.
Retreating defending bombers also use a hospital to reach a distant friendly
territory with room when no adjacent destination is available.

Build a workshop for 36 local materials (12 wood, 12 stone, 12 grain). Each workshop in a territory reduces
the local purchase cost of every troop type by one, except tanks and infantry.
The reduced cost cannot go below three less than that troop's normal cost.
In Blitz, each workshop reduces eligible costs by two, up to a total reduction
of four. Workshops remain in captured
territories.

Build a trading post for 30 local materials (10 wood, 10 stone, 10 grain).
In a territory with a trading post, local materials can be spent on anything:
troop purchases and infrastructure can use any material mix from that
territory's local stock. Trading posts remain in captured territories.

Build a transportation post for 30 local materials (10 wood, 10 stone, 10 grain). During the ferry phase,
you can transport any amount of materials from one friendly territory with a
transportation post to another friendly territory with a transportation post.
You can also transport between adjacent friendly territories when at least one
of those two territories has a transportation post. Transportation posts remain
in captured territories.

## Materials and troops

In standard games, at the start of each turn, each owned land territory
produces 1 wood, 1 stone, and 1 grain. In Blitz Chaos, every other surviving
player receives double production at the start of the active player's turn;
their bonus materials wait for allocation until their own turn. Player 1 starts
the first turn without income from a preceding turn. Owned ocean territories
(Hawaii and the trenches) do not produce
directly; instead, each one adds +1 wood, +1 stone, and +1 grain to every
adjacent owned land territory.
The player distributes factory production, any extra
materials needed to reach the minimum of nine, and bonuses for fully controlled
continents among their territories of choice. Select a territory and use **+1**,
**+10**, or **All** until the bonus is allocated. Unspent materials remain in
their territories.

During reinforcement, select an owned territory and a troop type, then press
**Buy**. Purchases use only that territory's local stock: land troops spend
grain (infantry can use any material type), ocean troops spend wood, and air
troops spend stone, unless that territory has a trading post, in which case any
local materials can be spent on any purchase. To move materials,
select the destination, press **Transfer**, and choose **+1**, **+10**, or
**All**. The chosen amount is drawn automatically from connected friendly
territories. Transfers may be repeated through multiple connected territories in
the same turn. Select **End Reinforcement** when finished. If a territory is
captured, its stored materials are moved automatically to the former owner's
closest remaining territory; if they have none, those materials are lost.

| Troop | Cost | Attack dice | Defense dice | Allowed territory | Limit per territory |
|---|---:|---:|---:|---|---:|
| Tank | 3 | 3 | 3 | Land | 8 |
| Battleship | 9 | 2 | 4 | Ocean | 6 |
| Fighter plane | 15 | 5 | 1 | Either | 5 |
| Infantry | 1 | 1 | 1 | Land | Unlimited |
| Bomber | 18 | 7 | 0 | Either | 4 |
| Submarine | 15 | Support | Support | Ocean | 2 |
| Aircraft carrier | 18 | 0 | 0 | Ocean | 3 |
| Materials ferry | 3 | 0 | 0 | Either | Unlimited |

In standard games, limits apply during setup, purchases, fortification, capture
and retreats. Blitz Chaos games have no troop limits.
Fortification moves only as many troops as fit. Retreating bombers and
battleships can be distributed among eligible territories with room; troops
that cannot find room are lost.

In standard games, each aircraft carrier provides three shared extra spaces for fighter planes
and bombers in its ocean territory, beyond their respective limits of
five and four plus any depot bonuses. Carriers do not fight and cannot hold or capture a territory
without another troop that can do so. A carrier cannot be fortified away if
the remaining aircraft would exceed the available capacity.

Ocean territories are Hawaii and the three trenches; all other territories are land.
Ocean territories do not count toward control of any continent.
Land territory borders follow the coastlines; the four ocean territories
appear as separate hexagonal regions. Click a colored region or its troop
marker to select it. Land-to-land connections require the rendered territories
to share a border, except that Iceland retains its original connections and
Argentina connects to Antarctic Peninsula, Wilkes Land to Eastern Australia,
South Africa to Enderby Land, North Africa to Brazil, Congo to Egypt, and
Mongolia to Afghanistan, and Kamchatka to Alaska. These connections
also govern transfers, fortification, and infantry retreats. Ocean connections
are unchanged. Lines connect adjacent territories; lines ending at opposite map
edges continue across the map seam.
Tonga Trench connects to Peru and Wilkes Land, Hawaii connects to the
Western United States, and Wilkes Land connects to Antarctic Peninsula.
Troop and terrain restrictions still determine which attacks are possible.
Hover over a territory to see its terrain and troop counts. Initial setup
uses free tanks on land and free battleships in the ocean. No player can start
with all four ocean territories.

## Battles and movement

Select an owned territory and an adjacent enemy territory, then press
**Battle**. All troops allowed in the destination participate except for
one troop left behind. The garrison is an ineligible troop if possible;
otherwise it is the cheapest troop available. Troops that cannot enter the
destination stay behind.
Submarines and carriers cannot be the only troops left to hold the source or
capture a territory; a non-support troop must remain in the source and participate.

When attacking land, battleships in adjacent friendly oceans can join a
land or air attack. Click each highlighted ocean to cycle how many of its
battleships join, then press **Start Battle**; selecting none starts an
ordinary attack. Each ocean must retain a non-support garrison. Battleships
cannot capture land alone: at least one attacking land or air troop must
survive. Once committed, the battle must continue until the land is captured
or no land or air attackers remain. Then choose adjacent friendly oceans
for surviving battleships to withdraw to.

Each troop fights at most one duel per battle. Identical types are paired
first; remaining troops are paired by closest type in the order tank, battleship,
fighter plane. Infantry can duel only tanks, after matching identical types.
Attacking bombers fight fighter planes first, then tanks, then battleships;
they never duel infantry. Each bomber that wins against a tank eliminates one
surviving defending infantry unit after all duels are complete.
Each troop rolls its attack or defense dice, and the higher total wins;
ties favor the defender. The losing troop is removed.

Unmatched infantry reinforce infantry already matched against tanks, split
as evenly as possible with at most two extra infantry per matchup. Each
infantry in the group rolls its die, and the dice are totaled together.
If the group loses, all its infantry are lost; defending hospitals still
evacuate the whole group instead.

In Blitz, after all possible one-on-one matchups are assigned, unmatched
combat troops reinforce matchups involving their own troop type. Reinforcements
are divided as evenly as possible among those matchups, up to three troops per
side. Each contributes its dice, and every member of a losing group dies.
Existing pairing restrictions still apply; defending bombers and support units
do not fight. Each winning attacking bomber in a group against tanks eliminates
one defending infantry after the duels.

After the duels, unmatched infantry facing surviving enemies with no tanks
must retreat. Their owner chooses an adjacent friendly land territory
for all of those infantry. If none is available, the infantry are lost without
rolling unless the defending territory has a hospital, which permits a retreat to a
nonadjacent friendly land territory. Defending infantry retreat first;
attacking infantry do not retreat if the enemy territory is empty, and can
capture it. The attacking garrison does not participate or retreat.

Defending bombers do not fight. Once all other defenders have been defeated
or retreated, surviving attackers force the bombers to retreat to adjacent
friendly territories with room, chosen by their owner. A hospital permits a
distant friendly destination if no adjacent one is available. If there is
no eligible destination or not enough room, the remaining bombers are lost.
If no attackers survive, the bombers stay and hold the territory.

Submarines are ocean-only support troops and do not duel. Each participating
submarine adds one attack die to every duel against a defending battleship;
each defending submarine adds one defense die to every duel against an
attacking battleship. The bonus does not apply against other troop types and
stacks for every participating submarine. In standard games, the base limit
is two submarines per territory; supply depots increase that limit.
In Blitz, each participating submarine adds three dice per applicable duel.

When all non-support defenders are gone and non-support attackers survive,
defending submarines retreat one at a time to other friendly ocean territories
with room. Their owner chooses each destination; if no eligible space remains,
the remaining submarines are lost. A submarine cannot hold a territory alone.
Defending aircraft carriers retreat in the same way after submarines.

If defenders remain, press **Battle** again to fight another round. If all defenders are defeated or retreat,
choose how many eligible survivors invade the captured territory (up to its
capacity) by typing a number in the invasion field; any excess aircraft stay
in the source. Fighter planes and bombers can capture and hold territories by
themselves.

During fortification, select two adjacent owned territories, choose a troop
type and a count, and press **Fortify**. You can fortify repeatedly in the
same fortification phase until you choose to end your turn. Troops must be
allowed in their destination, and at least one troop must remain in the source.

Materials ferries do not fight, hold or capture territory, or use aircraft
carrier spaces. When a territory is captured, its defending ferries are
destroyed and its materials return to the former owner as described above.
All ferries in an attacking source accompany a successful capture; choose
how many source materials they carry, including zero. If the attack fails
or continues, they and the materials remain at the source. Attack movement
does not use a ferry's relocation.

After ending attacks and before fortification, relocate each ferry at most
once (three times in Blitz) to any other friendly territory. Select its source and destination,
press **Move Ferry**, choose the material amount, and confirm. Ferries can
carry any amount of local materials, including materials transferred earlier
in the turn. Materials merge into the destination's local balance immediately.
You can also use **Transport Materials** to move any amount of materials
between two friendly territories that both have transportation posts.
Choose **Finish Ferries** when done, then fortify normally.
