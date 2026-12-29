import math, random

DEFAULT_RULES = {
    'domain': 'air',
    'alt_min': 12.0,
    'alt_max': 42.0,
    'zone_x': 0.0,
    'zone_z': 0.0,
    'zone_r': 80.0,
    'speed': 0.45,
    'hp': 30.0,
    'respawn_s': 6.0,
    'fire_r': 45.0,
    'turn_rate': 2.8,
    'accel': 12.0,
    'hit_r': 3.5,
    'break_lock_dot': 0.35,
    'dodge_dur_s': 0.45,
    'dodge_cd_s': 3.0,
    'salvo_count': 1,
    'salvo_gap_s': 0.65,
    'boost_mult': 1.65,
    'boost_dur_s': 1.5,
    'boost_cd_s': 5.0,
    'fuel_max': 100.0,
    'fuel_burn_s': 1.2,
    'boost_energy_max': 100.0,
    'boost_drain_s': 38.0,
    'boost_regen_s': 18.0,
    'boost_regen_delay_s': 1.2,
    'ammo_max': 12,
    'cargo_cap': 2,
    'aid_drop_r': 18.0,
    'pad_r': 14.0,
    'refuel_rate': 25.0,
    'village_x': 35.0,
    'village_z': 25.0,
    'village_decay_s': 0.8,
}

MISSILE_PRESETS = {
    'slow_heavy': {
        'role': 'craft', 'domain': 'air', 'alt_min': 12.0, 'alt_max': 42.0,
        'zone_x': 0.0, 'zone_z': 0.0, 'zone_r': 80.0, 'speed': 0.32, 'hp': 45.0,
        'respawn_s': 8.0, 'react': 'chase', 'fire_r': 55.0,
        'turn_rate': 1.4, 'accel': 6.0, 'hit_r': 4.8, 'break_lock_dot': 0.45,
        'dodge_dur_s': 0.45, 'dodge_cd_s': 3.0,
    },
    'fast_interceptor': {
        'role': 'craft', 'domain': 'air', 'alt_min': 16.0, 'alt_max': 48.0,
        'zone_x': 0.0, 'zone_z': 0.0, 'zone_r': 90.0, 'speed': 0.62, 'hp': 25.0,
        'respawn_s': 5.0, 'react': 'chase', 'fire_r': 65.0,
        'turn_rate': 5.2, 'accel': 22.0, 'hit_r': 2.8, 'break_lock_dot': 0.20,
        'dodge_dur_s': 0.45, 'dodge_cd_s': 3.0,
    },
}

class StoryboardUnitEnv:
    def __init__(self, rules=None, dt=1.0 / 24.0, max_steps=600):
        self.rules = dict(DEFAULT_RULES, **(rules or {}))
        self.dt = float(dt)
        self.max_steps = int(max_steps)
        self.rng = random.Random(1)
        self.reset(1)

    def reset(self, seed=None):
        if seed is not None:
            self.rng = random.Random(int(seed))
        r = self.rules
        self.steps = 0
        self.x = float(r['zone_x']) + self.rng.uniform(-10.0, 10.0)
        self.z = float(r['zone_z']) + self.rng.uniform(-10.0, 10.0)
        self.y = 0.5 * (float(r['alt_min']) + float(r['alt_max'])) if r['domain'] == 'air' else 0.0
        self.yaw = self.rng.uniform(-math.pi, math.pi)
        self.hp = float(r['hp'])
        self.respawn_timer = 0.0
        self.dodge_active = 0.0
        self.dodge_cd = 0.0
        self.boost_active = 0.0
        self.boost_cd = 0.0
        self.boost_energy = float(r['boost_energy_max'])
        self.boost_regen_wait = 0.0
        self.fuel = float(r['fuel_max'])
        self.ammo = int(r['ammo_max'])
        self.cargo = int(r['cargo_cap'])
        self.village_health = 100.0
        return self._obs(), {}

    def _obs(self):
        r = self.rules
        zr = max(1.0, float(r['zone_r']))
        return [
            (self.x - float(r['zone_x'])) / zr,
            (self.z - float(r['zone_z'])) / zr,
            self.y / max(1.0, float(r['alt_max'])),
            math.sin(self.yaw),
            math.cos(self.yaw),
            self.hp / max(1.0, float(r['hp'])),
            1.0 if self.respawn_timer > 0.0 else 0.0,
        ]

    def step(self, action):
        # action: (turn_delta, climb_delta, throttle_0_1, incoming_dmg)
        r = self.rules
        self.steps += 1
        turn, climb, thr, dmg = (float(action[i]) for i in range(4))
        dodge_req = float(action[4]) > 0.5 if len(action) > 4 else False
        self.dodge_active = max(0.0, self.dodge_active - self.dt)
        self.dodge_cd = max(0.0, self.dodge_cd - self.dt)
        if dodge_req and self.dodge_cd <= 0.0:
            self.dodge_active = max(0.1, float(r['dodge_dur_s']))
            self.dodge_cd = max(self.dodge_active, float(r['dodge_cd_s']))
        if self.dodge_active > 0.0:
            dmg = 0.0
        reward = 0.0
        if self.respawn_timer > 0.0:
            self.respawn_timer = max(0.0, self.respawn_timer - self.dt)
            if self.respawn_timer == 0.0:
                self.hp = float(r['hp'])
                self.x, self.z = float(r['zone_x']), float(r['zone_z'])
            return self._obs(), reward, self.steps >= self.max_steps, False, {}
        if dmg > 0.0:
            self.hp = max(0.0, self.hp - dmg)
            reward -= dmg * 0.05
            if self.hp <= 0.0:
                self.respawn_timer = max(0.5, float(r['respawn_s']))
                return self._obs(), reward - 1.0, self.steps >= self.max_steps, False, {'respawning': True}
        boost_req = float(action[5]) > 0.5 if len(action) > 5 else False
        drop_req = float(action[6]) > 0.5 if len(action) > 6 else False
        self.boost_active = max(0.0, self.boost_active - self.dt)
        self.boost_cd = max(0.0, self.boost_cd - self.dt)
        if boost_req and self.boost_cd <= 0.0 and self.boost_energy >= 15.0:
            self.boost_active = max(0.1, float(r['boost_dur_s']))
            self.boost_cd = max(self.boost_active, float(r['boost_cd_s']))
        if self.boost_active > 0.0 and self.boost_energy > 0.0:
            self.boost_energy = max(0.0, self.boost_energy - float(r['boost_drain_s']) * self.dt)
            self.boost_regen_wait = float(r['boost_regen_delay_s'])
        elif self.boost_regen_wait > 0.0:
            self.boost_regen_wait = max(0.0, self.boost_regen_wait - self.dt)
        else:
            self.boost_energy = min(float(r['boost_energy_max']), self.boost_energy + float(r['boost_regen_s']) * self.dt)
        thr_c = max(0.0, min(1.0, thr))
        self.fuel = max(0.0, self.fuel - float(r['fuel_burn_s']) * thr_c * self.dt)
        b_mult = float(r['boost_mult']) if (self.boost_active > 0.0 and self.boost_energy > 0.0) else (0.55 if self.fuel <= 0.0 else 1.0)
        self.yaw += max(-1.0, min(1.0, turn)) * 0.12
        spd = float(r['speed']) * thr_c * b_mult * 12.0 * self.dt
        self.x += math.sin(self.yaw) * spd
        self.z += math.cos(self.yaw) * spd
        if r['domain'] == 'air':
            ny = self.y + max(-1.0, min(1.0, climb)) * 6.0 * self.dt
            self.y = max(float(r['alt_min']), min(float(r['alt_max']), ny))
        dist = math.hypot(self.x - float(r['zone_x']), self.z - float(r['zone_z']))
        reward += 0.1 if dist <= float(r['zone_r']) else -0.2
        self.village_health = max(0.0, self.village_health - float(r['village_decay_s']) * self.dt)
        if dist <= float(r['pad_r']) and thr_c <= 0.2:
            self.fuel = min(float(r['fuel_max']), self.fuel + float(r['refuel_rate']) * self.dt)
            self.ammo = int(r['ammo_max'])
            self.cargo = int(r['cargo_cap'])
        v_dist = math.hypot(self.x - float(r['village_x']), self.z - float(r['village_z']))
        if drop_req and self.cargo > 0 and v_dist <= float(r['aid_drop_r']):
            self.cargo -= 1
            self.village_health = min(100.0, self.village_health + 25.0)
            reward += 2.0
        return self._obs(), reward, self.steps >= self.max_steps, False, {'zone_dist': dist, 'fuel': round(self.fuel, 2), 'village_health': round(self.village_health, 2)}

def _step_seeker(rk, tgt, dodging, dt):
    tx, ty, tz = tgt
    rx, ry, rz = rk['pos']
    dx, dy, dz = tx - rx, ty - ry, tz - rz
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist <= rk['hit_r'] and not dodging:
        return 'hit'
    if not rk['broken'] and dist > 1e-4:
        ux, uy, uz = dx / dist, dy / dist, dz / dist
        vx, vy, vz = rk['dir']
        align = vx * ux + vy * uy + vz * uz
        if dodging or align < rk['break_lock_dot']:
            rk['broken'] = True
        else:
            t = min(1.0, rk['turn_rate'] * dt)
            nx, ny, nz = vx + (ux - vx) * t, vy + (uy - vy) * t, vz + (uz - vz) * t
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            rk['dir'] = [nx / nl, ny / nl, nz / nl]
    rk['speed'] = min(rk['max_speed'], rk['speed'] + rk['accel'] * dt)
    rk['pos'] = [rx + rk['dir'][0] * rk['speed'] * dt, ry + rk['dir'][1] * rk['speed'] * dt, rz + rk['dir'][2] * rk['speed'] * dt]
    rk['age'] += dt
    return 'miss' if rk['age'] >= 6.0 else 'fly'


def benchmark_evasion(episodes=40, seed=1):
    report = {}
    dt = 0.05
    for name, rules in MISSILE_PRESETS.items():
        evaded = 0
        broken_locks = 0
        total_reward = 0.0
        for ep in range(int(episodes)):
            env = StoryboardUnitEnv(rules, dt=dt, max_steps=120)
            env.reset(int(seed) + ep)
            ang = env.rng.uniform(-0.4, 0.4)
            rk = {
                'pos': [env.x - math.sin(ang) * 42.0, env.y - 2.0, env.z - math.cos(ang) * 42.0],
                'dir': [math.sin(ang), 0.04, math.cos(ang)],
                'speed': 14.0, 'max_speed': 34.0, 'accel': float(rules['accel']),
                'turn_rate': float(rules['turn_rate']), 'hit_r': float(rules['hit_r']),
                'break_lock_dot': float(rules['break_lock_dot']), 'age': 0.0, 'broken': False,
            }
            hit = False
            for _ in range(120):
                d_rk = math.sqrt((env.x - rk['pos'][0]) ** 2 + (env.y - rk['pos'][1]) ** 2 + (env.z - rk['pos'][2]) ** 2)
                tti = d_rk / max(1.0, rk['speed'])
                dodge = 1.0 if (tti < 0.40 and env.dodge_cd <= 0.0) else 0.0
                _, rew, _, _, _ = env.step((0.85, 0.45, 1.0, 0.0, dodge))
                total_reward += rew
                st = _step_seeker(rk, (env.x, env.y, env.z), env.dodge_active > 0.0, dt)
                if st == 'hit':
                    hit = True
                    break
                if st == 'miss':
                    break
            if not hit:
                evaded += 1
            if rk['broken']:
                broken_locks += 1
        n = max(1, int(episodes))
        report[name] = {
            'episodes': int(episodes),
            'evaded': evaded,
            'evasion_rate': round(evaded / n, 3),
            'lock_break_rate': round(broken_locks / n, 3),
            'mean_reward': round(total_reward / n, 3),
        }
    return report


def search_missile_archetypes(target_bands=None, episodes=24, seed=1):
    bands = target_bands or {
        'heavy_flak': (0.70, 0.88),
        'mid_tracker': (0.45, 0.68),
        'tight_seeker': (0.18, 0.42),
    }
    rng = random.Random(int(seed))
    found = {}
    for _ in range(72):
        if len(found) == len(bands):
            break
        cand = dict(
            DEFAULT_RULES,
            speed=round(rng.uniform(0.30, 0.65), 2),
            turn_rate=round(rng.uniform(1.2, 6.2), 2),
            accel=round(rng.uniform(6.0, 26.0), 1),
            hit_r=round(rng.uniform(2.6, 5.4), 2),
            break_lock_dot=round(rng.uniform(0.10, 0.50), 2),
            salvo_count=rng.choice([1, 2, 3]),
            salvo_gap_s=round(rng.uniform(0.45, 1.15), 2),
        )
        evaded = 0
        dt = 0.05
        for ep in range(int(episodes)):
            env = StoryboardUnitEnv(cand, dt=dt, max_steps=120)
            env.reset(int(seed) + 100 + ep)
            ang = env.rng.uniform(-0.4, 0.4)
            rk = {
                'pos': [env.x - math.sin(ang) * 42.0, env.y - 2.0, env.z - math.cos(ang) * 42.0],
                'dir': [math.sin(ang), 0.04, math.cos(ang)],
                'speed': 14.0, 'max_speed': 34.0, 'accel': cand['accel'],
                'turn_rate': cand['turn_rate'], 'hit_r': cand['hit_r'],
                'break_lock_dot': cand['break_lock_dot'], 'age': 0.0, 'broken': False,
            }
            salvo = [dict(rk, delay=j * cand['salvo_gap_s']) for j in range(int(cand['salvo_count']))]
            hit = False
            for step_i in range(120):
                t_now = step_i * dt
                active = [m for m in salvo if t_now >= m['delay'] and m['age'] < 6.0]
                if not active and all(t_now >= m['delay'] for m in salvo):
                    break
                min_tti = min((math.sqrt((env.x - m['pos'][0]) ** 2 + (env.y - m['pos'][1]) ** 2 + (env.z - m['pos'][2]) ** 2) / max(1.0, m['speed']) for m in active), default=9.9)
                dodge = 1.0 if (min_tti < 0.40 and env.dodge_cd <= 0.0) else 0.0
                env.step((0.85, 0.45, 1.0, 0.0, dodge))
                for m in active:
                    if _step_seeker(m, (env.x, env.y, env.z), env.dodge_active > 0.0, dt) == 'hit':
                        hit = True
                        break
                if hit:
                    break
            if not hit:
                evaded += 1
        rate = round(evaded / max(1, int(episodes)), 3)
        for bname, (lo, hi) in bands.items():
            if bname not in found and lo <= rate <= hi:
                keys = ('domain', 'speed', 'turn_rate', 'accel', 'hit_r', 'break_lock_dot', 'dodge_dur_s', 'dodge_cd_s', 'salvo_count', 'salvo_gap_s')
                found[bname] = {
                    'evasion_rate': rate,
                    'card_line': 'role=craft ' + ' '.join(f'{k}={cand[k]}' for k in keys),
                }
                break
    return found


if __name__ == '__main__':
    import json
    print(json.dumps(benchmark_evasion(), indent=2))
