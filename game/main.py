import asyncio
import random
import pygame

# ---------------------------------------------------------------- Constants
GRID = 10
CELL = 45
MARGIN = 40
GAP = 80
LABEL_H = 30
BOARD_PX = GRID * CELL

WIDTH = MARGIN * 2 + BOARD_PX * 2 + GAP
HEIGHT = MARGIN + LABEL_H + BOARD_PX + 210

LEFT_X, RIGHT_X = MARGIN, MARGIN + BOARD_PX + GAP
BOARD_Y = MARGIN + LABEL_H + 40

FLEET = [4, 3, 3, 2, 2, 2, 1, 1, 1, 1]

# Cell states
EMPTY, SHIP, MISS, HIT = 0, 1, 2, 3

# Game states
STATE_MENU = 0
STATE_PLACING = 1
STATE_PLAYING = 2
STATE_GAME_OVER = 3
STATE_CONFIRM = 4

# Difficulty levels
DIFF_EASY = 0
DIFF_MEDIUM = 1
DIFF_HARD = 2

# Colors
BG = (20, 30, 50)
WATER = (40, 90, 150)
GRID_COLOR = (200, 220, 240)
SHIP_COLOR = (130, 140, 150)
MISS_COLOR = (235, 245, 255)
HIT_COLOR = (210, 40, 40)
SUNK_COLOR = (110, 15, 15)
TEXT_COLOR = (240, 240, 240)
BTN_COLOR = (60, 120, 200)
BTN_HOVER = (80, 140, 220)
BTN_ACTIVE = (40, 160, 80)


# ---------------------------------------------------------------- Logic
class Ship:
    def __init__(self, cells):
        self.cells = list(cells)
        self.hits = set()

    def hit(self, cell):
        if cell in self.cells:
            self.hits.add(cell)
            return True
        return False

    @property
    def sunk(self):
        return len(self.hits) == len(self.cells)


class Board:
    def __init__(self):
        self.grid = [[EMPTY] * GRID for _ in range(GRID)]
        self.ships = []

    def _can_place(self, cells):
        for x, y in cells:
            if not (0 <= x < GRID and 0 <= y < GRID):
                return False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < GRID and 0 <= ny < GRID and self.grid[ny][nx] == SHIP:
                        return False
        return True

    def place_randomly(self):
        while True:
            self.grid = [[EMPTY] * GRID for _ in range(GRID)]
            self.ships = []
            ok = True
            for size in FLEET:
                placed = False
                for _ in range(500):
                    horizontal = random.choice((True, False))
                    x = random.randint(0, GRID - 1)
                    y = random.randint(0, GRID - 1)
                    cells = [(x + i, y) if horizontal else (x, y + i) for i in range(size)]
                    if self._can_place(cells):
                        for cx, cy in cells:
                            self.grid[cy][cx] = SHIP
                        self.ships.append(Ship(cells))
                        placed = True
                        break
                if not placed:
                    ok = False
                    break
            if ok:
                return

    def ship_at(self, cell):
        for s in self.ships:
            if cell in s.cells:
                return s
        return None

    def already_shot(self, cell):
        x, y = cell
        return self.grid[y][x] in (MISS, HIT)

    def shoot(self, cell):
        x, y = cell
        if self.grid[y][x] == SHIP:
            self.grid[y][x] = HIT
            ship = self.ship_at(cell)
            ship.hit(cell)
            if ship.sunk:
                self._mark_around(ship)
                return True, ship
            return True, None
        self.grid[y][x] = MISS
        return False, None

    def _mark_around(self, ship):
        for x, y in ship.cells:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < GRID and 0 <= ny < GRID and self.grid[ny][nx] == EMPTY:
                        self.grid[ny][nx] = MISS

    @property
    def all_sunk(self):
        return all(s.sunk for s in self.ships)


class Game:
    PLAYER, COMPUTER = "player", "computer"

    def __init__(self, difficulty=DIFF_MEDIUM):
        self.difficulty = difficulty
        self.player_board = Board()
        self.computer_board = Board()
        self.computer_board.place_randomly()
        
        self.turn = self.PLAYER
        self.winner = None
        
        # AI variables
        self.ai_queue = []
        self.ai_delay = 0
        self.current_hits = []

        self.state = STATE_MENU
        self.prev_state = STATE_MENU
        self.status = "Выберите сложность и способ расстановки"
        
        self.ships_to_place = sorted(FLEET, reverse=True)
        self.is_horizontal = True

    def try_place_ship(self, cell):
        if not self.ships_to_place:
            return
        
        size = self.ships_to_place[0]
        x, y = cell
        cells = []
        for i in range(size):
            if self.is_horizontal:
                cells.append((x + i, y))
            else:
                cells.append((x, y + i))

        if self.player_board._can_place(cells):
            for cx, cy in cells:
                self.player_board.grid[cy][cx] = SHIP
            self.player_board.ships.append(Ship(cells))
            
            self.ships_to_place.pop(0)
            
            if not self.ships_to_place:
                self.state = STATE_PLAYING
                self.status = "Ваш ход"

    def player_shoot(self, cell):
        if self.winner or self.turn != self.PLAYER or self.state != STATE_PLAYING:
            return
        if self.computer_board.already_shot(cell):
            return
        hit, sunk = self.computer_board.shoot(cell)
        if self.computer_board.all_sunk:
            self.winner = self.PLAYER
            self.status = "Вы победили!"
            self.state = STATE_GAME_OVER
        elif hit:
            self.status = "Корабль потоплен! Ваш ход" if sunk else "Попадание! Ваш ход"
        else:
            self.status = "Мимо! Ход компьютера"
            self.turn = self.COMPUTER
            self.ai_delay = 700

    def computer_step(self):
        board = self.player_board
        cell = None

        if self.difficulty == DIFF_EASY:
            free = [(x, y) for x in range(GRID) for y in range(GRID) if not board.already_shot((x, y))]
            if free: cell = random.choice(free)
            
        elif self.difficulty == DIFF_MEDIUM:
            while self.ai_queue:
                c = self.ai_queue.pop()
                if not board.already_shot(c):
                    cell = c
                    break
            if cell is None:
                free = [(x, y) for x in range(GRID) for y in range(GRID) if not board.already_shot((x, y))]
                if free: cell = random.choice(free)
                
        elif self.difficulty == DIFF_HARD:
            if self.current_hits:
                is_horizontal = False
                is_vertical = False
                
                if len(self.current_hits) > 1:
                    hits_x = [h[0] for h in self.current_hits]
                    hits_y = [h[1] for h in self.current_hits]
                    if len(set(hits_x)) == 1: is_vertical = True
                    elif len(set(hits_y)) == 1: is_horizontal = True

                targets = []
                if is_horizontal:
                    min_x = min(h[0] for h in self.current_hits)
                    max_x = max(h[0] for h in self.current_hits)
                    y = self.current_hits[0][1]
                    targets = [(min_x - 1, y), (max_x + 1, y)]
                elif is_vertical:
                    min_y = min(h[1] for h in self.current_hits)
                    max_y = max(h[1] for h in self.current_hits)
                    x = self.current_hits[0][0]
                    targets = [(x, min_y - 1), (x, max_y + 1)]
                else:
                    hx, hy = self.current_hits[0]
                    targets = [(hx+1, hy), (hx-1, hy), (hx, hy+1), (hx, hy-1)]
                
                valid_targets = []
                for t in targets:
                    tx, ty = t
                    if 0 <= tx < GRID and 0 <= ty < GRID and not board.already_shot(t):
                        valid_targets.append(t)
                
                if valid_targets:
                    cell = random.choice(valid_targets)
            
            if cell is None:
                free = []
                for y in range(GRID):
                    for x in range(GRID):
                        if (x + y) % 2 == 0 and not board.already_shot((x, y)):
                            free.append((x, y))
                
                if not free:
                    free = [(x, y) for x in range(GRID) for y in range(GRID) 
                            if not board.already_shot((x, y))]
                
                if free: cell = random.choice(free)

        if cell is None: return

        hit, sunk = board.shoot(cell)
        
        # --- НОВАЯ ЛОГИКА СТАТУСОВ ---
        if board.all_sunk:
            self.winner = self.COMPUTER
            self.status = "Вы проиграли!"
            self.state = STATE_GAME_OVER
        elif hit:
            if sunk:
                self.status = "Компьютер потопил ваш корабль!"
            else:
                self.status = "Компьютер попал!"
                
            if self.difficulty == DIFF_HARD:
                self.current_hits.append(cell)
                if sunk:
                    self.current_hits.clear()
            elif self.difficulty == DIFF_MEDIUM:
                if sunk:
                    self.ai_queue.clear()
                else:
                    x, y = cell
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < GRID and 0 <= ny < GRID:
                            self.ai_queue.append((nx, ny))
            
            # Если компьютер попал, он ходит еще раз
            self.ai_delay = 700 
        else:
            self.status = "Компьютер промахнулся. Ваш ход"
            self.turn = self.PLAYER # Ход переходит игроку

    def update(self, dt):
        if self.winner or self.turn != self.COMPUTER or self.state != STATE_PLAYING:
            return
            
        self.ai_delay -= dt
        if self.ai_delay <= 0:
            # Если ход был передан игроку, но мы еще ждем (чтобы показать текст)
            if self.turn == self.PLAYER:
                return
            self.computer_step()


# ---------------------------------------------------------------- Rendering
class Renderer:
    def __init__(self, screen):
        self.screen = screen
        
        try:
            # Загружаем прицел (уменьшаем его до 32x32 для красоты)
            self.cursor_img = pygame.image.load('cursor.png').convert_alpha()
            self.cursor_img = pygame.transform.scale(self.cursor_img, (32, 32))
        except Exception as e:
            print(f"Не удалось загрузить cursor.png: {e}")
            self.cursor_img = None
            
        # --- Загружаем шрифты из папки assets ---
        try:
            # Загружаем обычный шрифт 18px
            self.font = pygame.font.Font("assets/font.ttf", 18)
            # Загружаем жирный шрифт 24px (если файла нет, берем обычный и делаем его жирным)
            try:
                self.big_font = pygame.font.Font("assets/font_bold.ttf", 24)
            except FileNotFoundError:
                self.big_font = pygame.font.Font("assets/font.ttf", 24)
                self.big_font.set_bold(True)
        except FileNotFoundError:
            print("ВНИМАНИЕ: Шрифты не найдены в папке assets! Использую системный.")
            self.font = pygame.font.SysFont("Arial", 18)
            self.big_font = pygame.font.SysFont("Arial", 24, bold=True)
        # ----------------------------------------------

        try:
            original_water = pygame.image.load('water.png').convert_alpha()
            self.water_img = pygame.transform.scale(original_water, (BOARD_PX, BOARD_PX))
            
            # --- Создаем затемняющий слой ---
            # Создаем такую же поверхность, как наша картинка, и заливаем её полупрозрачным черным
            dark_surface = pygame.Surface(self.water_img.get_size(), pygame.SRCALPHA)
            dark_surface.fill((0, 0, 0, 100)) # 100 — это степень затемнения (от 0 до 255). Можно менять.
            
            # Накладываем этот слой поверх картинки воды
            self.water_img.blit(dark_surface, (0, 0))
            # --------------------------------------
            
        except Exception as e:
            print(f"Не удалось загрузить water.png: {e}")
            self.water_img = None
        # --------------------------------------

        self.ghost_ok = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        
    def draw_button(self, text, x, y, w, h, is_active=False):
        rect = pygame.Rect(x, y, w, h)
        mouse = pygame.mouse.get_pos()
        color = BTN_ACTIVE if is_active else (BTN_HOVER if rect.collidepoint(mouse) else BTN_COLOR)
        pygame.draw.rect(self.screen, color, rect, border_radius=5)
        txt = self.font.render(text, True, (255, 255, 255))
        self.screen.blit(txt, (x + (w - txt.get_width()) // 2, y + (h - txt.get_height()) // 2))
        return rect

    def draw_board(self, board, ox, oy, show_ships):
        if self.water_img:
            self.screen.blit(self.water_img, (ox, oy))
        else:
            pygame.draw.rect(self.screen, WATER, (ox, oy, BOARD_PX, BOARD_PX))
        
        # 1. Рисуем воду, корабли, промахи и сетку
        for y in range(GRID):
            for x in range(GRID):
                rect = pygame.Rect(ox + x * CELL, oy + y * CELL, CELL, CELL)
                state = board.grid[y][x]
                               
                if state == SHIP and show_ships:
                    pygame.draw.rect(self.screen, SHIP_COLOR, rect.inflate(-6, -6), border_radius=8)
                    pygame.draw.rect(self.screen, (80, 90, 100), rect.inflate(-6, -6), 2, border_radius=8)
                elif state == MISS:
                    pygame.draw.circle(self.screen, MISS_COLOR, rect.center, 5)
                
                pygame.draw.rect(self.screen, GRID_COLOR, rect, 1)

        # 2. Рисуем попадания (крестики) и обводку потопленных кораблей
        for ship in board.ships:
            # Рисуем попадания
            for (x, y) in ship.hits:
                rect = pygame.Rect(ox + x * CELL, oy + y * CELL, CELL, CELL)
                
                if ship.sunk:
                    # ЕСЛИ КОРАБЛЬ ПОТОПЛЕН: заливаем темно-красным и рисуем крестик
                    pygame.draw.rect(self.screen, SUNK_COLOR, rect.inflate(-4, -4))
                    pygame.draw.line(self.screen, (255, 255, 255), (rect.x+8, rect.y+8), (rect.x+CELL-8, rect.y+CELL-8), 2)
                    pygame.draw.line(self.screen, (255, 255, 255), (rect.x+CELL-8, rect.y+8), (rect.x+8, rect.y+CELL-8), 2)
                else:
                    # ЕСЛИ КОРАБЛЬ ТОЛЬКО РАНЕН: рисуем красивый взрыв (как раньше)
                    pygame.draw.circle(self.screen, (255, 200, 0), rect.center, 10) # Желтый ореол
                    pygame.draw.circle(self.screen, HIT_COLOR, rect.center, 6)      # Красный центр
                    pygame.draw.line(self.screen, (255, 255, 255), (rect.x+8, rect.y+8), (rect.x+CELL-8, rect.y+CELL-8), 2)
                    pygame.draw.line(self.screen, (255, 255, 255), (rect.x+CELL-8, rect.y+8), (rect.x+8, rect.y+CELL-8), 2)
            
            # 3. Если корабль полностью потоплен — рисуем общую рамку вокруг него
            if ship.sunk:
                min_x = min(c[0] for c in ship.cells)
                max_x = max(c[0] for c in ship.cells)
                min_y = min(c[1] for c in ship.cells)
                max_y = max(c[1] for c in ship.cells)
                
                ship_rect = pygame.Rect(
                    ox + min_x * CELL, 
                    oy + min_y * CELL, 
                    (max_x - min_x + 1) * CELL, 
                    (max_y - min_y + 1) * CELL
                )
                # Яркая красная рамка вокруг всего корабля
                pygame.draw.rect(self.screen, (255, 0, 0), ship_rect.inflate(-4, -4), 3, border_radius=8)

    def draw_ghost(self, board, cell, size, is_horizontal):
        if not cell:
            return
        x, y = cell
        cells = [(x + i, y) if is_horizontal else (x, y + i) for i in range(size)]
        is_valid = board._can_place(cells)
        
        for cx, cy in cells:
            if 0 <= cx < GRID and 0 <= cy < GRID:
                rect = pygame.Rect(LEFT_X + cx * CELL, BOARD_Y + cy * CELL, CELL, CELL)
                color = (100, 255, 100, 128) if is_valid else (255, 100, 100, 128)
                surf = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
                surf.fill(color)
                self.screen.blit(surf, rect)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)

    def draw(self, game):
        self.screen.fill(BG)
        
        # --- Рисуем заголовок игры ---
        title_text = self.big_font.render('Игра "Морской бой"', True, TEXT_COLOR)
        # Размещаем по центру экрана, отступив 15 пикселей от верхнего края
        self.screen.blit(title_text, (WIDTH // 2 - title_text.get_width() // 2, 15))
        # ------------------------------------
        
        t1 = self.font.render("Ваше поле", True, TEXT_COLOR)
        t2 = self.font.render("Поле компьютера", True, TEXT_COLOR)
        self.screen.blit(t1, (LEFT_X, BOARD_Y - 25))
        self.screen.blit(t2, (RIGHT_X, BOARD_Y - 25))

        self.draw_board(game.player_board, LEFT_X, BOARD_Y, show_ships=True)
        self.draw_board(game.computer_board, RIGHT_X, BOARD_Y, show_ships=False)

        status_surf = self.big_font.render(game.status, True, TEXT_COLOR)
        self.screen.blit(status_surf, (WIDTH // 2 - status_surf.get_width() // 2, BOARD_Y + BOARD_PX + 15))

        buttons = {}

        if game.state == STATE_MENU:
            buttons['easy'] = self.draw_button("Легко", WIDTH//2 - 150, BOARD_Y + BOARD_PX + 50, 80, 30, game.difficulty == DIFF_EASY)
            buttons['med'] = self.draw_button("Средне", WIDTH//2 - 50, BOARD_Y + BOARD_PX + 50, 100, 30, game.difficulty == DIFF_MEDIUM)
            buttons['hard'] = self.draw_button("Сложно", WIDTH//2 + 70, BOARD_Y + BOARD_PX + 50, 80, 30, game.difficulty == DIFF_HARD)
            
            buttons['random'] = self.draw_button("Случайно", WIDTH//2 - 150, BOARD_Y + BOARD_PX + 90, 140, 35)
            buttons['manual'] = self.draw_button("Вручную", WIDTH//2 + 10, BOARD_Y + BOARD_PX + 90, 140, 35)

        elif game.state == STATE_PLACING:
            ship_size = game.ships_to_place[0] if game.ships_to_place else 0
            
            mouse_pos = pygame.mouse.get_pos()
            cell = cell_from_mouse_left(mouse_pos)
            
            if ship_size > 0:
                self.draw_ghost(game.player_board, cell, ship_size, game.is_horizontal)

            hint1 = self.font.render(f"Ставим {ship_size}-палубный (осталось: {len(game.ships_to_place)})", True, (200, 200, 200))
            hint2 = self.font.render("ЛКМ - поставить | ПКМ - убрать | R - повернуть", True, (150, 180, 220))
            
            self.screen.blit(hint1, (WIDTH // 2 - hint1.get_width() // 2, BOARD_Y + BOARD_PX + 40))
            self.screen.blit(hint2, (WIDTH // 2 - hint2.get_width() // 2, BOARD_Y + BOARD_PX + 65))

            buttons['rotate'] = self.draw_button("Повернуть (R)", WIDTH // 2 - 80, BOARD_Y + BOARD_PX + 100, 160, 30)
            buttons['restart'] = self.draw_button("Новая игра", WIDTH - MARGIN - 120, BOARD_Y + BOARD_PX + 100, 120, 30)

        elif game.state == STATE_PLAYING:
            buttons['restart'] = self.draw_button("Новая игра", WIDTH - MARGIN - 120, BOARD_Y + BOARD_PX + 50, 120, 30)

        elif game.state == STATE_GAME_OVER:
            buttons['restart'] = self.draw_button("Новая игра", WIDTH//2 - 80, BOARD_Y + BOARD_PX + 50, 160, 40)

        elif game.state == STATE_CONFIRM:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180)) 
            self.screen.blit(overlay, (0, 0))

            box_w, box_h = 300, 150
            box_x, box_y = WIDTH//2 - box_w//2, HEIGHT//2 - box_h//2
            pygame.draw.rect(self.screen, (50, 50, 50), (box_x, box_y, box_w, box_h), border_radius=10)
            pygame.draw.rect(self.screen, GRID_COLOR, (box_x, box_y, box_w, box_h), 2, border_radius=10)

            q_text = self.font.render("Начать новую игру?", True, TEXT_COLOR)
            self.screen.blit(q_text, (WIDTH//2 - q_text.get_width()//2, box_y + 30))

            buttons['confirm_yes'] = self.draw_button("Да", box_x + 30, box_y + 80, 100, 40)
            buttons['confirm_no'] = self.draw_button("Нет", box_x + 170, box_y + 80, 100, 40)

        
        # Рисуем наш кастомный курсор поверх всего
        if self.cursor_img:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            # Центрируем картинку относительно мышки
            self.screen.blit(self.cursor_img, (mouse_x - 16, mouse_y - 16))
   
        pygame.display.flip()
        return buttons


def cell_from_mouse_right(pos):
    mx, my = pos
    x = (mx - RIGHT_X) // CELL
    y = (my - BOARD_Y) // CELL
    if mx >= RIGHT_X and my >= BOARD_Y and 0 <= x < GRID and 0 <= y < GRID:
        return int(x), int(y)
    return None

def cell_from_mouse_left(pos):
    mx, my = pos
    x = (mx - LEFT_X) // CELL
    y = (my - BOARD_Y) // CELL
    if mx >= LEFT_X and mx < LEFT_X + BOARD_PX and my >= BOARD_Y and my < BOARD_Y + BOARD_PX:
        return int(x), int(y)
    return None


# ---------------------------------------------------------------- Main Loop
async def main():
    pygame.init()
    
    # Скрываем стандартный системный курсор
    pygame.mouse.set_visible(False)
    
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Морской бой")
    clock = pygame.time.Clock()

    game = Game()
    renderer = Renderer(screen)

    running = True
    while running:
        dt = clock.tick(60)
        buttons = renderer.draw(game)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and game.state == STATE_PLACING:
                    game.is_horizontal = not game.is_horizontal

            elif event.type == pygame.MOUSEBUTTONDOWN:
                pos = event.pos
                left_click = (event.button == 1)
                right_click = (event.button == 3)

                if game.state == STATE_MENU:
                    if buttons.get('easy') and buttons['easy'].collidepoint(pos): game.difficulty = DIFF_EASY
                    if buttons.get('med') and buttons['med'].collidepoint(pos): game.difficulty = DIFF_MEDIUM
                    if buttons.get('hard') and buttons['hard'].collidepoint(pos): game.difficulty = DIFF_HARD
                    
                    if buttons.get('random') and buttons['random'].collidepoint(pos):
                        game.player_board.place_randomly()
                        game.state = STATE_PLAYING
                        game.status = "Ваш ход"
                    if buttons.get('manual') and buttons['manual'].collidepoint(pos):
                        game.state = STATE_PLACING
                        game.status = "Расставьте корабли"

                elif buttons.get('restart') and buttons['restart'].collidepoint(pos):
                    if game.state == STATE_GAME_OVER:
                        game = Game(game.difficulty)
                    else:
                        game.prev_state = game.state
                        game.state = STATE_CONFIRM

                elif game.state == STATE_CONFIRM:
                    if buttons.get('confirm_yes') and buttons['confirm_yes'].collidepoint(pos):
                        game = Game(game.difficulty)
                    if buttons.get('confirm_no') and buttons['confirm_no'].collidepoint(pos):
                        game.state = game.prev_state

                elif game.state == STATE_PLACING:
                    if buttons.get('rotate') and buttons['rotate'].collidepoint(pos):
                        game.is_horizontal = not game.is_horizontal
                    else:
                        cell = cell_from_mouse_left(pos)
                        if cell:
                            if left_click:
                                game.try_place_ship(cell)
                            elif right_click:
                                ship = game.player_board.ship_at(cell)
                                if ship:
                                    for sx, sy in ship.cells:
                                        game.player_board.grid[sy][sx] = EMPTY
                                    game.player_board.ships.remove(ship)
                                    
                                    game.ships_to_place.append(len(ship.cells))
                                    game.ships_to_place.sort(reverse=True)
                
                elif game.state == STATE_PLAYING:
                    if left_click:
                        cell = cell_from_mouse_right(pos)
                        if cell: game.player_shoot(cell)

        game.update(dt)
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(main())