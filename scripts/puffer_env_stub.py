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
        self.yaw += max(-1.0, min(1.0, turn)) * 0.12
        spd = float(r['speed']) * max(0.0, min(1.0, thr)) * 12.0 * self.dt
        self.x += math.sin(self.yaw) * spd
        self.z += math.cos(self.yaw) * spd
        if r['domain'] == 'air':
            ny = self.y + max(-1.0, min(1.0, climb)) * 6.0 * self.dt
            self.y = max(float(r['alt_min']), min(float(r['alt_max']), ny))
        dist = math.hypot(self.x - float(r['zone_x']), self.z - float(r['zone_z']))
        reward += 0.1 if dist <= float(r['zone_r']) else -0.2
        return self._obs(), reward, self.steps >= self.max_steps, False, {'zone_dist': dist}

def benchmark_evasion(episodes=40, seed=1):
    report = {}
    for name, rules in MISSILE_PRESETS.items():
        evaded = 0
        total_reward = 0.0
        # Harder turn_rate / narrower break_lock_dot demands tighter timed dodge
        dodge_prob = max(0.25, min(0.95, 1.0 - (rules['turn_rate'] * 0.11) + (rules['break_lock_dot'] * 0.4)))
        for ep in range(int(episodes)):
            env = StoryboardUnitEnv(rules, dt=0.1, max_steps=40)
            env.reset(int(seed) + ep)
            hp0 = env.hp
            for st in range(40):
                incoming = 12.0 if st in (10, 25) else 0.0
                timed = 1.0 if (st in (9, 10, 24, 25) and env.rng.random() < dodge_prob) else 0.0
                _, rew, done, _, _ = env.step((0.5, 0.2, 1.0, incoming, timed))
                total_reward += rew
                if done:
                    break
            if env.hp == hp0:
                evaded += 1
        report[name] = {
            'episodes': int(episodes),
            'evaded': evaded,
            'evasion_rate': round(evaded / max(1, int(episodes)), 3),
            'mean_reward': round(total_reward / max(1, int(episodes)), 3),
        }
    return report


if __name__ == '__main__':
    import json
    print(json.dumps(benchmark_evasion(), indent=2))
