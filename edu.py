print("RUNNING edu.py - atualizado")

import pygame
import sys
import math
import random
from collections import deque

# ---------------------------
# Configurações iniciais
# ---------------------------
pygame.init()
pygame.mixer.init()  # inicializa som (se disponível)

LARGURA, ALTURA = 800, 600
TELA = pygame.display.set_mode((LARGURA, ALTURA))
pygame.display.set_caption("Protótipo - Jogo estilo LoL + Fortnite (Atualizado)")

clock = pygame.time.Clock()
FONT = pygame.font.SysFont(None, 26)

# Mundo
MAPA_LARGURA, MAPA_ALTURA = 2000, 2000

# Player
player_pos = [MAPA_LARGURA // 2, MAPA_ALTURA // 2]
player_vel = 5.0
player_max_hp = 100
player_hp = player_max_hp
player_size = 40

# Tempestade
storm_radius = 900.0
storm_shrink_speed = 0.02  # por ms
storm_center = (MAPA_LARGURA // 2, MAPA_ALTURA // 2)

# Tiros
BULLET_SPEED = 18.0
BULLET_LIFETIME = 2000  # ms
bullets = []

# Inimigos
enemies = []
ENEMY_SPAWN_INTERVAL = 1800  # ms
last_enemy_spawn = pygame.time.get_ticks()
enemy_id_counter = 0

# Loot (health packs)
health_packs = []

# Cooldown e efeitos
fire_cooldown = 200  # ms
last_shot = 0
muzzle_flashes = []  # lista de flashes temporários

# Visual tweaks
GRID_STEP = 100

# Sons (opcionais, sem arquivos externos)
# Se quiser adicionar sons, carregue aqui com pygame.mixer.Sound('arquivo.wav')

# ---------------------------
# Utilitários
# ---------------------------
def clamp(v, a, b):
    return max(a, min(b, v))

def normalize(dx, dy):
    dist = math.hypot(dx, dy)
    if dist == 0:
        return 0.0, 0.0
    return dx / dist, dy / dist

def world_to_screen(pos, camera_x, camera_y):
    return pos[0] - camera_x, pos[1] - camera_y

# ---------------------------
# Spawns
# ---------------------------
def spawn_enemy():
    global enemy_id_counter
    side = random.choice(['top', 'bottom', 'left', 'right'])
    if side == 'top':
        x = random.randint(0, MAPA_LARGURA)
        y = -50
    elif side == 'bottom':
        x = random.randint(0, MAPA_LARGURA)
        y = MAPA_ALTURA + 50
    elif side == 'left':
        x = -50
        y = random.randint(0, MAPA_ALTURA)
    else:
        x = MAPA_LARGURA + 50
        y = random.randint(0, MAPA_ALTURA)

    enemy = {
        'id': enemy_id_counter,
        'pos': [x, y],
        'speed': random.uniform(1.0, 2.0),
        'hp': random.randint(25, 45),
        'max_hp': 45,
        'size': random.randint(20, 34),
        'color': (200, 60, 60)
    }
    enemy_id_counter += 1
    enemies.append(enemy)

def spawn_health_pack(x, y):
    pack = {
        'pos': [x, y],
        'heal': random.randint(15, 30),
        'size': 12,
        'color': (60, 200, 80)
    }
    health_packs.append(pack)

# ---------------------------
# Desenho
# ---------------------------
def desenhar_mundo(camera_x, camera_y):
    # chão
    TELA.fill((34, 139, 34))
    # grade
    for x in range(0, MAPA_LARGURA + GRID_STEP, GRID_STEP):
        sx = x - camera_x
        pygame.draw.line(TELA, (0, 100, 0), (sx, -camera_y), (sx, MAPA_ALTURA - camera_y))
    for y in range(0, MAPA_ALTURA + GRID_STEP, GRID_STEP):
        sy = y - camera_y
        pygame.draw.line(TELA, (0, 100, 0), (-camera_x, sy), (MAPA_LARGURA - camera_x, sy))

def desenhar_tempestade(camera_x, camera_y):
    pygame.draw.circle(TELA, (100, 100, 255),
                       (int(storm_center[0] - camera_x), int(storm_center[1] - camera_y)),
                       int(max(0, storm_radius)), 3)

def desenhar_player(camera_x, camera_y, angle):
    # cria superfície do player (corpo + arma)
    surf = pygame.Surface((56, 44), pygame.SRCALPHA)
    # corpo (retângulo azul)
    pygame.draw.rect(surf, (20, 90, 220), (6, 12, 36, 20), border_radius=6)
    # cabeça simples
    pygame.draw.circle(surf, (180, 220, 255), (18, 18), 6)
    # arma (amarela) - desenhada à direita do corpo
    pygame.draw.rect(surf, (230, 200, 60), (42, 20, 18, 6))
    # mira (pequeno ponto amarelo no cursor) será desenhada separadamente

    rotated = pygame.transform.rotate(surf, -math.degrees(angle))
    rect = rotated.get_rect(center=(player_pos[0] - camera_x, player_pos[1] - camera_y))
    TELA.blit(rotated, rect.topleft)

def desenhar_bullets(camera_x, camera_y):
    for b in bullets:
        sx = int(b['pos'][0] - camera_x)
        sy = int(b['pos'][1] - camera_y)
        pygame.draw.circle(TELA, (255, 210, 80), (sx, sy), 6)
        # rastro simples
        if 'trail' in b:
            for i, p in enumerate(b['trail']):
                alpha = max(10, 120 - i * 20)
                col = (255, 200, 80, alpha)
                s = pygame.Surface((6, 6), pygame.SRCALPHA)
                s.fill(col)
                TELA.blit(s, (int(p[0] - camera_x) - 3, int(p[1] - camera_y) - 3))

def desenhar_enemies(camera_x, camera_y):
    for e in enemies:
        sx = int(e['pos'][0] - camera_x)
        sy = int(e['pos'][1] - camera_y)
        pygame.draw.circle(TELA, e['color'], (sx, sy), e['size'])
        # barra de vida
        hp_ratio = clamp(e['hp'] / e['max_hp'], 0.0, 1.0)
        bar_w = int(e['size'] * 2 * hp_ratio)
        pygame.draw.rect(TELA, (0, 0, 0), (sx - e['size'], sy - e['size'] - 10, e['size'] * 2, 6))
        pygame.draw.rect(TELA, (0, 220, 0), (sx - e['size'], sy - e['size'] - 10, bar_w, 6))

def desenhar_health_packs(camera_x, camera_y):
    for p in health_packs:
        sx = int(p['pos'][0] - camera_x)
        sy = int(p['pos'][1] - camera_y)
        pygame.draw.rect(TELA, p['color'], (sx - p['size']//2, sy - p['size']//2, p['size'], p['size']))
        pygame.draw.line(TELA, (255,255,255), (sx-3, sy), (sx+3, sy), 2)
        pygame.draw.line(TELA, (255,255,255), (sx, sy-3), (sx, sy+3), 2)

def desenhar_muzzle_flashes(camera_x, camera_y):
    for f in muzzle_flashes:
        sx = int(f['pos'][0] - camera_x)
        sy = int(f['pos'][1] - camera_y)
        radius = int(6 * (1 - f['age'] / f['life']))
        color = (255, 240, 120)
        if radius > 0:
            pygame.draw.circle(TELA, color, (sx, sy), radius)

def desenhar_hud():
    hp_text = FONT.render(f"HP: {int(player_hp)} / {player_max_hp}", True, (255, 255, 255))
    enemies_text = FONT.render(f"Inimigos: {len(enemies)}", True, (255, 255, 255))
    packs_text = FONT.render(f"Health Packs: {len(health_packs)}", True, (255, 255, 255))
    TELA.blit(hp_text, (10, 10))
    TELA.blit(enemies_text, (10, 36))
    TELA.blit(packs_text, (10, 62))

# ---------------------------
# Loop principal
# ---------------------------
running = True
paused = False

while running:
    dt = clock.tick(60)
    now = pygame.time.get_ticks()

    # Eventos
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            if event.key == pygame.K_p:
                paused = not paused

    if paused:
        # desenha pausa simples
        TELA.fill((20, 20, 20))
        pause_text = FONT.render("PAUSADO - pressione P para continuar", True, (255,255,255))
        TELA.blit(pause_text, (LARGURA//2 - pause_text.get_width()//2, ALTURA//2))
        pygame.display.flip()
        continue

    # Movimento do player
    keys = pygame.key.get_pressed()
    dx = dy = 0.0
    if keys[pygame.K_w]:
        dy -= player_vel
    if keys[pygame.K_s]:
        dy += player_vel
    if keys[pygame.K_a]:
        dx -= player_vel
    if keys[pygame.K_d]:
        dx += player_vel
    if dx != 0 and dy != 0:
        dx *= 0.7071
        dy *= 0.7071

    player_pos[0] += dx
    player_pos[1] += dy
    player_pos[0] = clamp(player_pos[0], 0, MAPA_LARGURA)
    player_pos[1] = clamp(player_pos[1], 0, MAPA_ALTURA)

    # Câmera
    camera_x = player_pos[0] - LARGURA // 2
    camera_y = player_pos[1] - ALTURA // 2

    # Tempestade
    storm_radius -= storm_shrink_speed * dt
    storm_radius = max(0, storm_radius)
    dist = math.hypot(player_pos[0] - storm_center[0], player_pos[1] - storm_center[1])
    if dist > storm_radius:
        player_hp -= 0.02 * dt  # dano por segundo escalado por dt

    # Mouse e ângulo
    mouse_x, mouse_y = pygame.mouse.get_pos()
    world_mouse_x = mouse_x + camera_x
    world_mouse_y = mouse_y + camera_y
    angle = math.atan2(world_mouse_y - player_pos[1], world_mouse_x - player_pos[0])

    # Tiro com mouse (aperta e segura)
    mouse_buttons = pygame.mouse.get_pressed()
    if mouse_buttons[0] and now - last_shot >= fire_cooldown:
        last_shot = now
        # posição da ponta da arma (offset do player)
        gun_offset_x = math.cos(angle) * 30
        gun_offset_y = math.sin(angle) * 30
        bx = player_pos[0] + gun_offset_x
        by = player_pos[1] + gun_offset_y
        bullet = {
            'pos': [bx, by],
            'vel': [math.cos(angle) * BULLET_SPEED, math.sin(angle) * BULLET_SPEED],
            'spawn': now,
            'damage': 25,
            'trail': deque(maxlen=6)
        }
        bullets.append(bullet)
        # cria muzzle flash
        muzzle_flashes.append({'pos': [bx, by], 'spawn': now, 'life': 120, 'age': 0})

    # Atualiza balas
    for b in bullets[:]:
        b['pos'][0] += b['vel'][0]
        b['pos'][1] += b['vel'][1]
        b['trail'].appendleft((b['pos'][0], b['pos'][1]))
        if now - b['spawn'] > BULLET_LIFETIME:
            bullets.remove(b)
            continue
        # colisão com inimigos
        for e in enemies[:]:
            if math.hypot(b['pos'][0] - e['pos'][0], b['pos'][1] - e['pos'][1]) < e['size'] + 6:
                e['hp'] -= b['damage']
                if b in bullets:
                    bullets.remove(b)
                break

    # Atualiza muzzle flashes
    for f in muzzle_flashes[:]:
        f['age'] = now - f['spawn']
        if f['age'] > f['life']:
            muzzle_flashes.remove(f)

    # Spawn de inimigos
    if now - last_enemy_spawn >= ENEMY_SPAWN_INTERVAL:
        last_enemy_spawn = now
        spawn_enemy()

    # Atualiza inimigos (perseguem o player)
    for e in enemies[:]:
        dx_e = player_pos[0] - e['pos'][0]
        dy_e = player_pos[1] - e['pos'][1]
        nx, ny = normalize(dx_e, dy_e)
        e['pos'][0] += nx * e['speed']
        e['pos'][1] += ny * e['speed']

        # colisão com player
        if math.hypot(e['pos'][0] - player_pos[0], e['pos'][1] - player_pos[1]) < e['size'] + player_size/2:
            player_hp -= 0.12 * e['speed'] * dt / 16.0  # dano escalado
            # empurra inimigo um pouco
            e['pos'][0] -= nx * 4
            e['pos'][1] -= ny * 4

        # morte do inimigo
        if e['hp'] <= 0:
            if random.random() < 0.6:
                spawn_health_pack(e['pos'][0], e['pos'][1])
            enemies.remove(e)

    # Coleta health packs
    for p in health_packs[:]:
        if math.hypot(p['pos'][0] - player_pos[0], p['pos'][1] - player_pos[1]) < player_size/2 + p['size']:
            player_hp += p['heal']
            player_hp = min(player_hp, player_max_hp)
            health_packs.remove(p)

    # GAME OVER
    if player_hp <= 0:
        print("Morreu!")
        running = False

    # Render
    desenhar_mundo(camera_x, camera_y)
    desenhar_tempestade(camera_x, camera_y)
    desenhar_health_packs(camera_x, camera_y)
    desenhar_enemies(camera_x, camera_y)
    desenhar_bullets(camera_x, camera_y)
    desenhar_muzzle_flashes(camera_x, camera_y)
    desenhar_player(camera_x, camera_y, angle)

    # mira no cursor
    pygame.draw.circle(TELA, (255, 255, 0), (mouse_x, mouse_y), 4)

    # HUD
    desenhar_hud()

    pygame.display.flip()

pygame.quit()
sys.exit()
