"""How big and how small each fish can get in the game, and the sizes to build for it. python sizes.py prints the table.
100% = the fish as built = the game's usual weight (Fishing::usualWeight). Weight goes with the cube of the length.
Weights are min_weight / max_weight in fish_species; change them here too when they change there, and build again."""
import math
STEP = 25
SMALL = .5                            # Fishing::sizeFor at a level 1 spot
BIG = 1.5 * 1.2 * 1.1 * 1.1           # level 20 spot, growth tonic, golden hour, full-power cast
WEIGHT = dict(sunfish=(.5, 2), bluegill=(.5, 3), bullhead_catfish=(1, 5), koi=(3, 10), largemouth_bass=(2, 8), snapping_turtle=(10, 30), golden_koi=(8, 15), creek_chub=(.25, 2), rainbow_trout=(1, 6), brown_trout=(2, 10), smallmouth_bass=(2, 7), walleye=(3, 15),
    salmon=(5, 25), river_sturgeon=(20, 80), ghost_catfish=(15, 40), perch=(.5, 3), crappie=(.5, 4), channel_catfish=(3, 20), lake_lm_bass=(3, 12), carp=(5, 30), northern_pike=(5, 25), lake_trout=(5, 30), muskie=(10, 50), albino_muskie=(20, 60), mackerel=(1, 5), sea_bass=(2, 10),
    summer_flounder=(2, 12), red_snapper=(3, 15), yellowfin_tuna=(15, 80), barracuda=(5, 30), swordfish=(50, 200), scalloped_hammerhead=(80, 300), blue_marlin=(100, 500), spectral_jellyfish=(2, 5), american_eel=(2, 8))


def usual(n): a, b = WEIGHT[n]; return a + (b - a) / 2.8
def scale(n, lb): return (lb / usual(n)) ** (1 / 3)
def limits(n): a, b = WEIGHT[n]; return scale(n, a * SMALL), scale(n, b * BIG)
def steps(n):
    """Every size from just below the smallest to just above the biggest it can be."""
    lo, hi = limits(n); return list(range(int(lo * 100 // STEP) * STEP, math.ceil(hi * 100 / STEP) * STEP + 1, STEP))


if __name__ == "__main__":
    print("| Fish | Usual | Lightest to heaviest possible | Length | Sizes built |\n|---|---|---|---|---|")
    for n in sorted(WEIGHT): a, b = WEIGHT[n]; lo, hi = limits(n); q = steps(n); print(f"| {n} | {usual(n):.1f} lb | {a * SMALL:.2f} to {b * BIG:.1f} lb | {lo:.0%} to {hi:.0%} | {q[0]}% to {q[-1]}% |")
