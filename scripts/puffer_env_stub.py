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
