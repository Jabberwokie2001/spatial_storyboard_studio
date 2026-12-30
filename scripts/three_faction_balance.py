import random

FACTION_CARDS = {
    'alpha': {'group': 'alpha', 'react_group': 'beta', 'hp': 6, 'ac': 12, 'dmg': 2, 'atk_bonus': 4, 'fire_r': 90, 'leash_r': 180, 'speed': 0.45},
    'beta': {'group': 'beta', 'react_group': 'gamma', 'hp': 6, 'ac': 13, 'dmg': 2, 'atk_bonus': 4, 'fire_r': 82, 'leash_r': 180, 'speed': 0.40},
    'gamma': {'group': 'gamma', 'react_group': 'alpha', 'hp': 7, 'ac': 12, 'dmg': 2, 'atk_bonus': 3, 'fire_r': 88, 'leash_r': 180, 'speed': 0.48},
}

def simulate(ticks: int = 600, seed: int = 7) -> dict:
    rng = random.Random(seed)
    wins = {k: 0 for k in FACTION_CARDS}
    names = list(FACTION_CARDS)
    for _ in range(ticks):
        for a_name in names:
            a = FACTION_CARDS[a_name]
            b = FACTION_CARDS[a['react_group']]
            hp_a, hp_b = a['hp'], b['hp']
            while hp_a > 0 and hp_b > 0:
                if rng.randint(1, 20) + a['atk_bonus'] >= b['ac']:
                    hp_b -= a['dmg']
                if hp_b > 0 and rng.randint(1, 20) + b['atk_bonus'] >= a['ac']:
                    hp_a -= b['dmg']
            wins[a_name if hp_a > 0 else b['group']] += 1
    total = sum(wins.values())
    return {k: round(v / total, 4) for k, v in wins.items()}

if __name__ == '__main__':
    shares = simulate()
    for k, v in shares.items():
        assert 0.15 <= v <= 0.55, f'{k} out of bounds: {v}'
    print('Final shares:', shares)
    print('OK')
