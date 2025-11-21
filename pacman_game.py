"""
Клон Pac-Man                               
Реалізація класичної аркади на Python 3.8+ та Pygame 2.0+.
Керування:
    - Стрілки: Вектор руху
    - ESC: Пауза (зміна стану FSM)
    - SPACE: Старт / Продовжити
"""
import math
import random
from enum import Enum
from typing import List, Tuple
import pygame

## 1. Глобальні константи

# Геометрія та розміри
TILE_SIZE = 24  # Розмір одного тайлу в пікселях 
MAP_WIDTH = 28  # Ширина карти в тайлах
MAP_HEIGHT = 31  # Висота карти в тайлах
HUD_HEIGHT = 60  # Висота HUD 

SCREEN_WIDTH = MAP_WIDTH * TILE_SIZE
SCREEN_HEIGHT = MAP_HEIGHT * TILE_SIZE + HUD_HEIGHT

# Фізика та час
PLAYER_SPEED = 120.0  # Швидкість гравця (px/sec)
GHOST_SPEED = 95.0  # Стандартна швидкість NPC (px/sec)
FRIGHTENED_SPEED = 70.0  # Швидкість NPC в режимі Frightened (px/sec)
FRIGHTENED_DURATION = 7.0  # Тривалість Frightened (sec)
SCATTER_DURATION = 7.0  # Тривалість Scatter (sec)
CHASE_DURATION = 20.0  # Тривалість Chase (sec)
FPS = 60  # Цільова частота кадрів

# Ігрові очки
PELLET_SCORE = 10
POWER_PELLET_SCORE = 50
GHOST_SCORE = 200  # Базові очки за з'їденого привида

# Палітра кольорів (RGB)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BLUE = (33, 33, 255)  # Колір стін
DARK_BLUE = (0, 0, 120)  # Обведення стін
YELLOW = (255, 255, 0)  # Pac-Man
RED = (255, 0, 0)  # Blinky
PINK = (255, 184, 255)  # Pinky
CYAN = (0, 255, 255)  # Inky
ORANGE = (255, 184, 82)  # Clyde
FRIGHTENED_BLUE = (0, 0, 180)  # Колір привидів у Frightened
PELLET_COLOR = (255, 205, 155)  # Колір цяток


## 2. Допоміжні структури (Enums)

class GhostMode(Enum):
    """Стани FSM (Finite State Machine) для привидів."""
    SCATTER = 0  # Режим "розбігання" по кутах
    CHASE = 1  # Режим переслідування
    FRIGHTENED = 2  # Режим вразливості


class Direction(Enum):
    """Іменовані вектори руху."""
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)
    STOP = (0, 0)


# Кешовані вектори Pygame для руху
DIR_VECTORS = {
    Direction.UP: pygame.Vector2(0, -1),
    Direction.DOWN: pygame.Vector2(0, 1),
    Direction.LEFT: pygame.Vector2(-1, 0),
    Direction.RIGHT: pygame.Vector2(1, 0),
    Direction.STOP: pygame.Vector2(0, 0),
}

# Кешовані протилежні напрямки
OPPOSITE_DIRECTION = {
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT,
    Direction.RIGHT: Direction.LEFT,
    Direction.STOP: Direction.STOP,
}


## 3. Клас Map (Ігровий рівень)

class Map:
    """
    Керує парсингом, геометрією та рендерингом статичного рівня.
    """
    def __init__(self):
        # Схема рівня (ASCII)
        # #: Стіна, .: Цятка, o: Енерджайзер
        # P: Старт гравця, G: Старт привидів, -: Ворота
        self.layout = [
            "############################",
            "#............##............#",
            "#.####.#####.##.#####.####.#",
            "#o####.#####.##.#####.####o#",
            "#.####.#####.##.#####.####.#",
            "#..........................#",
            "#.####.##.########.##.####.#",
            "#.####.##.########.##.####.#",
            "#......##....##....##......#",
            "######.##### ## #####.######",
            "######.##### ## #####.######",
            "######.##          ##.######",
            "######.## ###--### ##.######",
            "######.## #  GG  # ##.######",
            "      .   #  GG  #   .      ",
            "######.## #      # ##.######",
            "######.## ######## ##.######",
            "######.##    ##    ##.######",
            "######.## ######## ##.######",
            "#............##............#",
            "#.####.#####.##.#####.####.#",
            "#.####.#####.##.#####.####.#",
            "#o..##.......P .......##..o#",
            "###.##.##.########.##.##.###",
            "###.##.##.########.##.##.###",
            "#......##....##....##......#",
            "#.##########.##.##########.#",
            "#.##########.##.##########.#",
            "#..........................#",
            "############################",
        ]
        self.width = len(self.layout[0])
        self.height = len(self.layout)

        # `set()` для швидкої перевірки колізій (O(1))
        self.walls = set()
        self.pellets = set()
        self.power_pellets = set()
        self.gates = set()

        self.player_start = (13, 23)
        self.ghost_starts: List[Tuple[int, int]] = []
        self.gate_row = None  # Y-координата воріт "будинку"
        self._parse()

    def _parse(self):
        """Парсинг схеми рівня у структури даних."""
        for y, row in enumerate(self.layout):
            for x, symbol in enumerate(row):
                if symbol == '#':
                    self.walls.add((x, y))
                elif symbol == '.':
                    self.pellets.add((x, y))
                elif symbol == 'o':
                    self.power_pellets.add((x, y))
                elif symbol == 'P':
                    self.player_start = (x, y)
                elif symbol == 'G':
                    self.ghost_starts.append((x, y))
                elif symbol == '-':
                    self.gates.add((x, y))

        # Визначення Y-координати воріт
        gate_rows = {y for _, y in self.gates}
        self.gate_row = min(gate_rows) if gate_rows else None

    def is_walkable(self, x: int, y: int, ignore_gates: bool = False) -> bool:
        """Перевірка прохідності тайлу (для навігації)."""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return False  # За межами карти
        if not ignore_gates and (x, y) in self.gates:
            return False  # Ворота (для гравця)
        return (x, y) not in self.walls  # Не стіна

    def draw(self, surface: pygame.Surface):
        """Рендеринг статики рівня (стіни, цятки, ворота)."""
        # Стіни
        for x, y in self.walls:
            rect = pygame.Rect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE)
            pygame.draw.rect(surface, BLUE, rect)
            pygame.draw.rect(surface, DARK_BLUE, rect, 2)  # Обведення

        # Ворота
        if self.gates:
            for x, y in self.gates:
                rect = pygame.Rect(
                    x * TILE_SIZE,
                    y * TILE_SIZE + TILE_SIZE // 3,
                    TILE_SIZE,
                    TILE_SIZE // 3,
                )
                pygame.draw.rect(surface, WHITE, rect)

        # Звичайні цятки
        for x, y in self.pellets:
            center = (x * TILE_SIZE + TILE_SIZE // 2, y * TILE_SIZE + TILE_SIZE // 2)
            pygame.draw.circle(surface, PELLET_COLOR, center, 3)

        # Енерджайзери
        # Ефект мерехтіння через перевірку системного часу
        flash = (pygame.time.get_ticks() // 250) % 2
        for x, y in self.power_pellets:
            center = (x * TILE_SIZE + TILE_SIZE // 2, y * TILE_SIZE + TILE_SIZE // 2)
            radius = 6 if flash else 4
            pygame.draw.circle(surface, WHITE, center, radius)


## 4. Клас Player (Гравець)

class Player:
    
    def __init__(self, game_map: Map):
        self.map = game_map
        self.speed = PLAYER_SPEED
        self.position = pygame.Vector2(0, 0)  # Позиція (Vector2)
        self.direction = Direction.STOP  # Поточний вектор руху
        self.next_direction = Direction.STOP  # Буфер наступного напрямку
        self.mouth_angle = 45  # Для анімації
        self.mouth_opening = False
        self.reset()

    def reset(self):
        """Скидання гравця на стартову позицію."""
        start_x, start_y = self.map.player_start
        # Позиція центрується в тайлі
        self.position.xy = (
            start_x * TILE_SIZE + TILE_SIZE / 2,
            start_y * TILE_SIZE + TILE_SIZE / 2,
        )
        self.direction = Direction.LEFT
        self.next_direction = Direction.LEFT
        self.mouth_angle = 45
        self.mouth_opening = False

    def get_tile(self) -> Tuple[int, int]:
        """Отримання координат тайлу гравця."""
        return (int(self.position.x // TILE_SIZE), int(self.position.y // TILE_SIZE))

    def is_centered(self) -> bool:
        tile_x, tile_y = self.get_tile()
        center = pygame.Vector2(
            tile_x * TILE_SIZE + TILE_SIZE / 2,
            tile_y * TILE_SIZE + TILE_SIZE / 2,
        )
        # Допуск < 2px для похибок float
        return self.position.distance_to(center) < 2

    def can_move(self, direction: Direction) -> bool:
        if direction == Direction.STOP:
            return True
        tile_x, tile_y = self.get_tile()
        dx, dy = direction.value
        return self.map.is_walkable(tile_x + dx, tile_y + dy)

    def handle_input(self, pressed):
        """Обробка натискань, збереження в буфер `next_direction`."""
        if pressed[pygame.K_LEFT]:
            self.next_direction = Direction.LEFT
        elif pressed[pygame.K_RIGHT]:
            self.next_direction = Direction.RIGHT
        elif pressed[pygame.K_UP]:
            self.next_direction = Direction.UP
        elif pressed[pygame.K_DOWN]:
            self.next_direction = Direction.DOWN

    def update(self, dt: float):
        """Оновлення фізики, анімації та логіки "прив'язки" до сітки."""
        
        # Обробка буфера вводу (поворот)
        if self.is_centered():
            if self.can_move(self.next_direction):
                self.direction = self.next_direction
        
        # Розрахунок потенційного зміщення
        movement_vec = DIR_VECTORS[self.direction] * self.speed * dt

        # [FIX] Логіка "прив'язки" до сітки для уникнення застрягання в стінах.
        current_tile_x, current_tile_y = self.get_tile()
        current_center = pygame.Vector2(
            current_tile_x * TILE_SIZE + TILE_SIZE / 2,
            current_tile_y * TILE_SIZE + TILE_SIZE / 2
        )

        # Цільовий тайл
        dx, dy = self.direction.value
        next_tile_x = current_tile_x + dx
        next_tile_y = current_tile_y + dy

        # Якщо наступний тайл - стіна:
        if not self.map.is_walkable(next_tile_x, next_tile_y) and (dx != 0 or dy != 0):
            
            # ...і рух перетинає межу тайлу:
            
            # Рух ВПРАВО:
            if self.direction == Direction.RIGHT and (self.position.x + movement_vec.x) > current_center.x:
                self.position.x = current_center.x  # Прив'язка
                self.direction = Direction.STOP      # Зупинка
                movement_vec.x = 0                   # Обнулення зміщення

            # Рух ВЛІВО:
            elif self.direction == Direction.LEFT and (self.position.x + movement_vec.x) < current_center.x:
                self.position.x = current_center.x
                self.direction = Direction.STOP
                movement_vec.x = 0

            # Рух ВНИЗ:
            elif self.direction == Direction.DOWN and (self.position.y + movement_vec.y) > current_center.y:
                self.position.y = current_center.y
                self.direction = Direction.STOP
                movement_vec.y = 0
                
            # Рух ВГОРУ:
            elif self.direction == Direction.UP and (self.position.y + movement_vec.y) < current_center.y:
                self.position.y = current_center.y
                self.direction = Direction.STOP
                movement_vec.y = 0

        # Застосування фінального зміщення
        self.position += movement_vec

        # Обробка бічних тунелів (порталів)
        if self.position.x < -TILE_SIZE / 2:
            self.position.x = SCREEN_WIDTH - TILE_SIZE / 2
        elif self.position.x > SCREEN_WIDTH - TILE_SIZE / 2:
            self.position.x = TILE_SIZE / 2

        # Вертикальні межі карти
        min_y = TILE_SIZE / 2
        max_y = MAP_HEIGHT * TILE_SIZE - TILE_SIZE / 2
        self.position.y = max(min_y, min(self.position.y, max_y))

        # Анімація рота
        if self.direction == Direction.STOP:
            # Додаткова перевірка повороту при зупинці
            if self.is_centered() and self.can_move(self.next_direction):
                 self.direction = self.next_direction
            return  # Не анімувати, якщо стоїмо

        if self.mouth_opening:
            self.mouth_angle += 4  # Швидкість анімації
            if self.mouth_angle >= 45:
                self.mouth_opening = False
        else:
            self.mouth_angle -= 4
            if self.mouth_angle <= 5:
                self.mouth_opening = True

    def draw(self, surface: pygame.Surface):
        """Рендеринг гравця (тіло та анімований рот)."""
        radius = TILE_SIZE // 2 - 2
        pos = (int(self.position.x), int(self.position.y))

        # Карта кутів для анімації рота
        direction_angles = {
            Direction.RIGHT: 0,
            Direction.DOWN: 90,
            Direction.LEFT: 180,
            Direction.UP: 270,
            Direction.STOP: 0,
        }
        
        # Розрахунок геометрії "рота"
        base = math.radians(direction_angles[self.direction])
        mouth = math.radians(self.mouth_angle)
        start_angle = base + mouth
        end_angle = base - mouth

        # Тіло (коло)
        pygame.draw.circle(surface, YELLOW, pos, radius)

        # Рот (трикутник-маска)
        if self.direction != Direction.STOP:
            pygame.draw.polygon(
                surface,
                BLACK,
                [
                    pos,
                    (
                        pos[0] + radius * math.cos(start_angle),
                        pos[1] + radius * math.sin(start_angle),
                    ),
                    (
                        pos[0] + radius * math.cos(end_angle),
                        pos[1] + radius * math.sin(end_angle),
                    ),
                ],
            )


## 5. Клас Ghost (NPC)

class Ghost:
    """
    Керує FSM, ШІ (евристиками) та рухом NPC-привидів.
    """
    def __init__(self, game_map: Map, color, ghost_type: str, home_corner: Tuple[int, int], start_idx: int):
        self.map = game_map
        self.color = color
        self.ghost_type = ghost_type  # Тип привида (впливає на ШІ)
        self.home_corner = home_corner  # Цільовий кут для режиму Scatter
        self.start_idx = start_idx  # Індекс стартової позиції
        
        self.speed = GHOST_SPEED
        self.mode = GhostMode.SCATTER
        self.position = pygame.Vector2(0, 0)
        self.direction = Direction.LEFT
        self.frightened_timer = 0.0
        self.in_house = True  # Прапор перебування в "будинку"
        self.reset()

    def reset(self):
        start = self.map.ghost_starts[self.start_idx]
        self.position.xy = (
            start[0] * TILE_SIZE + TILE_SIZE / 2,
            start[1] * TILE_SIZE + TILE_SIZE / 2,
        )
        self.direction = random.choice([Direction.LEFT, Direction.RIGHT])
        self.mode = GhostMode.SCATTER
        self.speed = GHOST_SPEED
        self.frightened_timer = 0.0
        self.in_house = True

    def get_tile(self) -> Tuple[int, int]:
        """Отримання координат тайлу привида."""
        return (int(self.position.x // TILE_SIZE), int(self.position.y // TILE_SIZE))

    def set_mode(self, mode: GhostMode):
        """Перемикання стану FSM (Chase, Scatter, Frightened)."""
        if self.mode == mode:
            return  # Ігнорувати, якщо стан той самий
        
        self.mode = mode
        if mode == GhostMode.FRIGHTENED:
            # Frightened: зміна швидкості, таймер, розворот
            self.speed = FRIGHTENED_SPEED
            self.frightened_timer = FRIGHTENED_DURATION
            self.direction = OPPOSITE_DIRECTION[self.direction]
        else:
            self.speed = GHOST_SPEED

    def _gate_target(self) -> Tuple[int, int]:
        if not self.map.gates:
            return self.home_corner  # Безпечне значення
        current_x, _ = self.get_tile()
        # Знаходимо найближчий тайл воріт по осі X
        return min(self.map.gates, key=lambda cell: abs(cell[0] - current_x))

    def _target_tile(self, player: Player) -> Tuple[int, int]:

        
        # Якщо в будинку, ціль - вихід
        if self.in_house:
            return self._gate_target()  

        player_tile = player.get_tile()

        # Режим Scatter: ціль - домашній кут
        if self.mode == GhostMode.SCATTER:
            return self.home_corner  

        # Режим Frightened: ціль - випадковий тайл
        if self.mode == GhostMode.FRIGHTENED:
            return (
                random.randint(0, self.map.width - 1),
                random.randint(0, self.map.height - 1),
            )

        # Режим Chase (поведінка залежить від типу):
        
        # BLINKY (Червоний): Пряме переслідування
        if self.ghost_type == "BLINKY":
            return player_tile

        # PINKY (Рожевий): Намагається "забігти наперед" на 4 тайли
        if self.ghost_type == "PINKY":
            dx, dy = player.direction.value
            return (player_tile[0] + dx * 4, player_tile[1] + dy * 4)

        # INKY (Блакитний): Рандомний офсет від гравця
        if self.ghost_type == "INKY":
            offset = random.randint(-3, 3)
            return (player_tile[0] + offset, player_tile[1] - offset)

        # CLYDE (Помаранчевий):
        if self.ghost_type == "CLYDE":
            my_tile = self.get_tile()
            # Якщо близько (< 6), тікає в кут
            if pygame.Vector2(my_tile).distance_to(player_tile) < 6:
                return self.home_corner
            return player_tile  # Інакше - переслідує

        return player_tile

    def _valid_directions(self) -> List[Direction]:
        tile_x, tile_y = self.get_tile()
        valid: List[Direction] = []
        opposite = OPPOSITE_DIRECTION.get(self.direction, Direction.STOP)

        for direction in [Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT]:
            dx, dy = direction.value
            
            # Перевіряємо прохідність (ігноруємо ворота, якщо ми в 'будинку')
            if not self.map.is_walkable(tile_x + dx, tile_y + dy, ignore_gates=self.in_house):
                continue
            
            # Заборона розвороту (якщо є інші варіанти)
            if direction == opposite and valid:
                continue
                
            valid.append(direction)

        # Обробка глухого кута (дозволити розворот)
        if not valid and opposite != Direction.STOP:
            dx, dy = opposite.value
            if self.map.is_walkable(tile_x + dx, tile_y + dy, ignore_gates=self.in_house):
                valid.append(opposite)
        
        if not valid:
            valid.append(self.direction)  # Запасний варіант
            
        return valid

    def _choose_direction(self, player: Player):
        target = pygame.Vector2(self._target_tile(player))
        options = self._valid_directions()
        
        # Frightened: випадковий вибір
        if self.mode == GhostMode.FRIGHTENED:
            random.shuffle(options)
            best_dir = options[0]
        else:
            # Scatter/Chase: жадібний пошук (min відстань)
            best_dir = options[0]
            best_distance = float("inf")
            my_tile = pygame.Vector2(self.get_tile())

            for direction in options:
                dx, dy = direction.value
                next_tile = my_tile + (dx, dy)
                dist = next_tile.distance_to(target)
                
                if dist < best_distance:
                    best_distance = dist
                    best_dir = direction
                    
        self.direction = best_dir

    def update(self, player: Player, dt: float):
        
        # Оновлення таймера Frightened
        if self.mode == GhostMode.FRIGHTENED:
            self.frightened_timer -= dt
            if self.frightened_timer <= 0:
                self.mode = GhostMode.SCATTER
                self.speed = GHOST_SPEED

        # Перерахунок ШІ (тільки в центрі тайлу)
        if player is not None and self._is_centered():
            self._choose_direction(player)

        # Застосування руху
        movement = DIR_VECTORS[self.direction] * self.speed * dt
        self.position += movement

        # Логіка виходу з "будинку"
        if self.in_house and self.map.gate_row is not None:
            if self.get_tile()[1] < self.map.gate_row:
                self.in_house = False

        # Обробка бічних тунелів
        if self.position.x < -TILE_SIZE / 2:
            self.position.x = SCREEN_WIDTH - TILE_SIZE / 2
        elif self.position.x > SCREEN_WIDTH - TILE_SIZE / 2:
            self.position.x = TILE_SIZE / 2

        # [ВИПРАВЛЕННЯ]
        # Вертикальні межі карти (щоб привиди не виходили за екран)
        min_y = TILE_SIZE / 2
        max_y = MAP_HEIGHT * TILE_SIZE - TILE_SIZE / 2
        self.position.y = max(min_y, min(self.position.y, max_y))

    def _is_centered(self) -> bool:
        tile_x, tile_y = self.get_tile()
        center = pygame.Vector2(
            tile_x * TILE_SIZE + TILE_SIZE / 2,
            tile_y * TILE_SIZE + TILE_SIZE / 2,
        )
        return self.position.distance_to(center) < 2

    def draw(self, surface: pygame.Surface):
        center = (int(self.position.x), int(self.position.y))
        radius = TILE_SIZE // 2 - 2

        # Визначення кольору (звичайний / Frightened)
        if self.mode == GhostMode.FRIGHTENED:
            # Ефект мерехтіння перед завершенням Frightened
            is_flashing = self.frightened_timer < 2 and int(self.frightened_timer * 4) % 2
            color = WHITE if is_flashing else FRIGHTENED_BLUE
        else:
            color = self.color

        # Тіло (еліпс + прямокутник)
        body_rect = pygame.Rect(
            center[0] - radius,
            center[1] - radius,
            radius * 2,
            radius * 2,
        )
        pygame.draw.ellipse(surface, color, body_rect)
        pygame.draw.rect(surface, color, (center[0] - radius, center[1], radius * 2, radius))

        # Хвилястий низ (маска)
        wave_width = radius // 2
        for i in range(4):
            x = center[0] - radius + i * wave_width
            points = [
                (x, center[1] + radius),
                (x + wave_width / 2, center[1] + radius - 4),
                (x + wave_width, center[1] + radius),
            ]
            pygame.draw.polygon(surface, BLACK, points)

        # Очі (якщо не Frightened)
        if self.mode != GhostMode.FRIGHTENED:
            eye_offset = 5
            eye_radius = 4
            # Білки
            pygame.draw.circle(surface, WHITE, (center[0] - eye_offset, center[1] - 3), eye_radius)
            pygame.draw.circle(surface, WHITE, (center[0] + eye_offset, center[1] - 3), eye_radius)
            # Зіниці (відстежують напрямок)
            pupil = DIR_VECTORS[self.direction] * 2
            pygame.draw.circle(surface, BLACK, (center[0] - eye_offset + int(pupil.x), center[1] - 3 + int(pupil.y)), 2)
            pygame.draw.circle(surface, BLACK, (center[0] + eye_offset + int(pupil.x), center[1] - 3 + int(pupil.y)), 2)


## 6. Клас Game (Ядро гри)

class Game:
    """
    Головний клас гри. Керує FSM станів, ігровим циклом та об'єктами.
    """
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Pac-Man Clone (Python/Pygame)")
        self.clock = pygame.time.Clock()
        
        # Завантаження шрифтів
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 24)

        # Головний FSM стану гри
        self.state = "MENU"  # "MENU", "PLAYING", "PAUSED", "GAME_OVER", "LEVEL_COMPLETE"
        self.score = 0
        self.lives = 3
        self.level = 1

        # Контейнери ігрових об'єктів
        self.map = Map()
        self.player = Player(self.map)
        self.ghosts = self._create_ghosts()
        
        # Глобальний таймер режимів привидів
        self.mode_timer = 0.0
        self.current_mode = GhostMode.SCATTER

    def _create_ghosts(self) -> List[Ghost]:
        return [
            Ghost(self.map, RED, "BLINKY", (MAP_WIDTH - 2, 1), 0),
            Ghost(self.map, PINK, "PINKY", (1, 1), 1),
            Ghost(self.map, CYAN, "INKY", (MAP_WIDTH - 2, MAP_HEIGHT - 2), 2),
            Ghost(self.map, ORANGE, "CLYDE", (1, MAP_HEIGHT - 2), 3),
        ]

    def reset_level(self):
        # Перестворення карти для відновлення цяток
        self.map = Map()
        self.player = Player(self.map)
        self.ghosts = self._create_ghosts()
        self.mode_timer = 0.0
        self.current_mode = GhostMode.SCATTER

    def reset_game(self):
        self.score = 0
        self.lives = 3
        self.level = 1
        self.reset_level()

    def update_ghost_modes(self, dt: float):                  
        
        # Таймер Scatter/Chase призупиняється під час Frightened
        if any(g.mode == GhostMode.FRIGHTENED for g in self.ghosts):
            return

        self.mode_timer += dt
        
        # Scatter -> Chase
        if self.current_mode == GhostMode.SCATTER and self.mode_timer > SCATTER_DURATION:
            self.current_mode = GhostMode.CHASE
            self.mode_timer = 0.0
        # Chase -> Scatter
        elif self.current_mode == GhostMode.CHASE and self.mode_timer > CHASE_DURATION:
            self.current_mode = GhostMode.SCATTER
            self.mode_timer = 0.0
        
        # Застосування нового режиму до всіх привидів
        for ghost in self.ghosts:
            ghost.set_mode(self.current_mode)

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False  # Сигнал на закриття гри
            
            if event.type == pygame.KEYDOWN:
                if self.state == "MENU":
                    if event.key == pygame.K_SPACE:
                        self.state = "PLAYING"
                        self.reset_game()
                    elif event.key == pygame.K_q:
                        return False

                elif self.state == "PLAYING":
                    if event.key == pygame.K_ESCAPE:
                        self.state = "PAUSED"

                elif self.state == "PAUSED":
                    if event.key == pygame.K_ESCAPE:
                        self.state = "PLAYING"

                elif self.state in {"GAME_OVER", "LEVEL_COMPLETE"}:
                    if event.key == pygame.K_SPACE:
                        if self.state == "GAME_OVER":
                            self.reset_game()
                        else:
                            # Перехід на наступний рівень
                            self.level += 1
                            self.reset_level()
                        self.state = "PLAYING"
        return True

    def handle_collisions(self):
        player_tile = self.player.get_tile()

        # Зіткнення: Гравець <-> Цятки
        if player_tile in self.map.pellets:
            self.map.pellets.remove(player_tile)
            self.score += PELLET_SCORE

        # Зіткнення: Гравець <-> Енерджайзери
        if player_tile in self.map.power_pellets:
            self.map.power_pellets.remove(player_tile)
            self.score += POWER_PELLET_SCORE
            # Активація режиму Frightened
            for ghost in self.ghosts:
                ghost.set_mode(GhostMode.FRIGHTENED)

        # Зіткнення: Гравець <-> Привиди
        for ghost in self.ghosts:
            distance = self.player.position.distance_to(ghost.position)
            
            # Поріг колізії
            if distance < TILE_SIZE / 2:
                # Випадок: Гравець з'їв привида
                if ghost.mode == GhostMode.FRIGHTENED:
                    self.score += GHOST_SCORE
                    ghost.reset()  # Скидання привида
                else:
                    # Випадок: Привид з'їв гравця
                    self.lives -= 1
                    if self.lives <= 0:
                        self.state = "GAME_OVER"
                    else:
                        # Скидання позицій персонажів
                        self.player.reset()
                        for g in self.ghosts:
                            g.reset()
                    return  # Вихід, щоб уникнути подвійних колізій

    def check_victory(self):
        """Перевірка умови перемоги (всі цятки зібрані)."""
        if not self.map.pellets and not self.map.power_pellets:
            self.state = "LEVEL_COMPLETE"

    def draw_ui(self):
        """Рендеринг HUD (інтерфейс гравця)."""
        # Фон для HUD
        hud_rect = pygame.Rect(0, MAP_HEIGHT * TILE_SIZE, SCREEN_WIDTH, HUD_HEIGHT)
        pygame.draw.rect(self.screen, BLACK, hud_rect)
        
        # Позиція тексту HUD
        y = MAP_HEIGHT * TILE_SIZE + 10  
        
        score_text = self.font.render(f"Score: {self.score}", True, WHITE)
        lives_text = self.font.render(f"Lives: {self.lives}", True, WHITE)
        level_text = self.font.render(f"Level: {self.level}", True, WHITE)

        self.screen.blit(score_text, (20, y))
        self.screen.blit(lives_text, (SCREEN_WIDTH // 2 - 60, y))
        self.screen.blit(level_text, (SCREEN_WIDTH - 150, y))

    def draw_menu(self):
        """Рендеринг екрану головного меню."""
        self.screen.fill(BLACK)
        title = self.font.render("PAC-MAN CLONE", True, YELLOW)
        prompt = self.small_font.render("Press SPACE to Play, Q to Quit", True, WHITE)
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 200)))
        self.screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 300)))

    def draw_overlay(self, text: str, sub: str, color=WHITE):
        """Рендеринг напівпрозорих оверлеїв (Пауза, Game Over)."""
        # Напівпрозорий фон
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))  # 180 - рівень альфа-каналу
        self.screen.blit(overlay, (0, 0))
        
        # Відображення тексту
        title = self.font.render(text, True, color)
        subtitle = self.small_font.render(sub, True, WHITE)
        
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20)))
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 30)))

    def draw_game(self):
        """Основна функція рендерингу ігрової сцени."""
        self.screen.fill(BLACK)
        self.map.draw(self.screen)
        for ghost in self.ghosts:
            ghost.draw(self.screen)
        self.player.draw(self.screen)
        self.draw_ui()

    def run(self):
        """Головний ігровий цикл (Game Loop)."""
        running = True
        while running:
            # Розрахунок delta time (dt)
            dt = self.clock.tick(FPS) / 1000.0

            # 1. Обробка подій (Ввід)
            running = self.handle_events()
            if not running:
                break

            # 2. Оновлення стану (Логіка)
            if self.state == "PLAYING":
                keys = pygame.key.get_pressed()
                self.player.handle_input(keys)
                
                self.player.update(dt)
                self.update_ghost_modes(dt)
                for ghost in self.ghosts:
                    ghost.update(self.player, dt)
                
                self.handle_collisions()
                self.check_victory()

            # 3. Рендеринг (Відмальовка)
            if self.state == "MENU":
                self.draw_menu()
            else:
                # Малюємо ігрову сцену (завжди)
                self.draw_game()
                
                # Малюємо оверлеї (якщо потрібно)
                if self.state == "PAUSED":
                    self.draw_overlay("PAUSED", "Press ESC to resume", YELLOW)
                
                # [FIX] Виправлено на 'elif', щоб Game Over не перекривався
                elif self.state == "GAME_OVER":
                    self.draw_overlay("GAME OVER", "Press SPACE to restart", RED)
                
                elif self.state == "LEVEL_COMPLETE":
                    self.draw_overlay("LEVEL COMPLETE", "Press SPACE for next level", YELLOW)

            # Відображення кадру
            pygame.display.flip()

        pygame.quit()


## 7. Точка входу

def main():
    """Ініціалізація та запуск гри."""
    game = Game()
    game.run()

if __name__ == "__main__":
    main()