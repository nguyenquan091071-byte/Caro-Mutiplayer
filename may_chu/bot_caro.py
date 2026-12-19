"""Bot Caro 19x19: 3 cấp độ, Hard dùng Minimax + Alpha-Beta.

Adapter khớp chính xác với XuLyTranDau._lay_nuoc_di_bot() của nhóm:
    BotCaro.chon_nuoc_di(ban_co, phe_bot, cap_do) -> (hang, cot)

Bàn cờ dùng "X", "O" và "" (ô trống). Module không thay đổi bàn cờ đầu vào.
Python 3.10+, chỉ dùng thư viện chuẩn.
"""
from __future__ import annotations

import random
from typing import Iterable, Optional, Sequence

try:
    from dung_chung.hang_so import KICH_THUOC_BAN_CO as SIZE, SO_QUAN_THANG as WIN_LENGTH
except ImportError:  # pragma: no cover - fallback chạy unit test ngoài source tree
    SIZE = 19
    WIN_LENGTH = 5

EMPTY = ""
SYMBOLS = {"X", "O"}
WIN_SCORE = 1_000_000_000

# Chấm một dãy quân liên tiếp theo độ dài và số đầu còn mở.
_PATTERN_SCORES = {
    (5, 2): 50_000_000,
    (5, 1): 30_000_000,
    (4, 2): 2_000_000,
    (4, 1): 300_000,
    (3, 2): 80_000,
    (3, 1): 12_000,
    (2, 2): 2_000,
    (2, 1): 300,
    (1, 2): 40,
    (1, 1): 5,
}
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def validate_board(board: Sequence[Sequence[str]]) -> None:
    if not isinstance(board, (list, tuple)) or len(board) != SIZE:
        raise ValueError("Bàn cờ phải có 19 hàng.")
    for row in board:
        if not isinstance(row, (list, tuple)) or len(row) != SIZE:
            raise ValueError("Mỗi hàng của bàn cờ phải có 19 ô.")
        for cell in row:
            if cell not in (EMPTY, "X", "O"):
                raise ValueError("Ô bàn cờ chỉ được là '', 'X' hoặc 'O'.")


def _inside(row: int, col: int) -> bool:
    return 0 <= row < SIZE and 0 <= col < SIZE


def check_winner_from_move(
    board: Sequence[Sequence[str]], row: int, col: int
) -> Optional[str]:
    if not _inside(row, col):
        return None
    symbol = board[row][col]
    if symbol not in SYMBOLS:
        return None
    for dr, dc in DIRECTIONS:
        count = 1
        for sign in (-1, 1):
            r, c = row + sign * dr, col + sign * dc
            while _inside(r, c) and board[r][c] == symbol:
                count += 1
                r += sign * dr
                c += sign * dc
        if count >= WIN_LENGTH:
            return symbol
    return None


def _winner_already_on_board(board: Sequence[Sequence[str]]) -> Optional[str]:
    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] in SYMBOLS:
                winner = check_winner_from_move(board, row, col)
                if winner:
                    return winner
    return None


def _candidate_moves(board: Sequence[Sequence[str]], radius: int = 2) -> list[tuple[int, int]]:
    occupied = [
        (r, c)
        for r in range(SIZE)
        for c in range(SIZE)
        if board[r][c] in SYMBOLS
    ]
    if not occupied:
        center = SIZE // 2
        return [(center, center)]

    candidates: set[tuple[int, int]] = set()
    for row, col in occupied:
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                r, c = row + dr, col + dc
                if _inside(r, c) and board[r][c] == EMPTY:
                    candidates.add((r, c))
    return sorted(candidates)


def _line_count(
    board: Sequence[Sequence[str]], row: int, col: int, symbol: str, dr: int, dc: int
) -> tuple[int, int]:
    """Đếm run qua ô giả định (row,col) và số đầu còn trống."""
    count = 1
    open_ends = 0
    for sign in (-1, 1):
        r, c = row + sign * dr, col + sign * dc
        while _inside(r, c) and board[r][c] == symbol:
            count += 1
            r += sign * dr
            c += sign * dc
        if _inside(r, c) and board[r][c] == EMPTY:
            open_ends += 1
    return count, open_ends


def _score_at(board: list[list[str]], row: int, col: int, symbol: str) -> int:
    total = 0
    for dr, dc in DIRECTIONS:
        count, open_ends = _line_count(board, row, col, symbol, dr, dc)
        if count >= WIN_LENGTH:
            return WIN_SCORE
        total += _PATTERN_SCORES.get((count, open_ends), 0)
    return total


def _find_immediate_wins(
    board: list[list[str]], symbol: str, moves: Iterable[tuple[int, int]]
) -> list[tuple[int, int]]:
    wins: list[tuple[int, int]] = []
    for row, col in moves:
        if board[row][col] != EMPTY:
            continue
        board[row][col] = symbol
        won = check_winner_from_move(board, row, col) == symbol
        board[row][col] = EMPTY
        if won:
            wins.append((row, col))
    return wins


def _rank_moves(
    board: list[list[str]], symbol: str, moves: Iterable[tuple[int, int]], limit: int
) -> list[tuple[int, int]]:
    opponent = "O" if symbol == "X" else "X"
    scored: list[tuple[int, int, int]] = []
    for row, col in moves:
        board[row][col] = symbol
        attack = _score_at(board, row, col, symbol)
        board[row][col] = opponent
        defense = _score_at(board, row, col, opponent)
        board[row][col] = EMPTY
        # Phòng thủ có trọng số lớn, nhưng không lấn át nước thắng ngay (đã xử lý riêng).
        scored.append((attack + int(defense * 1.15), row, col))
    scored.sort(key=lambda item: (item[0], -abs(item[1] - SIZE // 2) - abs(item[2] - SIZE // 2)), reverse=True)
    return [(row, col) for _, row, col in scored[:limit]]


def _evaluate_board(board: list[list[str]], bot_symbol: str) -> int:
    """Đánh giá theo từng run một lần, tránh cộng lặp điểm cho từng quân trong run."""
    opponent = "O" if bot_symbol == "X" else "X"
    score = 0

    for row in range(SIZE):
        for col in range(SIZE):
            symbol = board[row][col]
            if symbol not in SYMBOLS:
                continue
            for dr, dc in DIRECTIONS:
                prev_r, prev_c = row - dr, col - dc
                if _inside(prev_r, prev_c) and board[prev_r][prev_c] == symbol:
                    continue  # Không chấm lại cùng một run.

                count = 0
                r, c = row, col
                while _inside(r, c) and board[r][c] == symbol:
                    count += 1
                    r += dr
                    c += dc
                if count >= WIN_LENGTH:
                    value = WIN_SCORE
                else:
                    open_ends = 0
                    if _inside(prev_r, prev_c) and board[prev_r][prev_c] == EMPTY:
                        open_ends += 1
                    if _inside(r, c) and board[r][c] == EMPTY:
                        open_ends += 1
                    value = _PATTERN_SCORES.get((count, open_ends), 0)

                score += value if symbol == bot_symbol else -int(value * 1.10)
    return score


def _minimax_alpha_beta(
    board: list[list[str]],
    depth: int,
    alpha: int,
    beta: int,
    current_symbol: str,
    bot_symbol: str,
    candidate_limit: int,
) -> int:
    opponent = "O" if current_symbol == "X" else "X"
    moves = _candidate_moves(board)
    if not moves:
        return 0

    maximizing = current_symbol == bot_symbol
    ordered = _rank_moves(board, current_symbol, moves, candidate_limit)
    best = -WIN_SCORE * 2 if maximizing else WIN_SCORE * 2

    for row, col in ordered:
        board[row][col] = current_symbol
        if check_winner_from_move(board, row, col) == current_symbol:
            score = WIN_SCORE + depth if maximizing else -WIN_SCORE - depth
        elif depth <= 1:
            score = _evaluate_board(board, bot_symbol)
        else:
            score = _minimax_alpha_beta(
                board, depth - 1, alpha, beta, opponent, bot_symbol, candidate_limit
            )
        board[row][col] = EMPTY

        if maximizing:
            best = max(best, score)
            alpha = max(alpha, best)
        else:
            best = min(best, score)
            beta = min(beta, best)
        if beta <= alpha:
            break

    return best


def _normalize_difficulty(difficulty: str) -> str:
    if not isinstance(difficulty, str):
        raise ValueError("Độ khó phải là de, trung_binh hoặc kho.")
    key = difficulty.strip().lower().replace(" ", "_")
    if key in {"easy", "de", "dễ", "de_dang", "dễ_dàng"}:
        return "de"
    if key in {"medium", "normal", "trung_binh", "trung_bình", "vua", "vừa"}:
        return "trung_binh"
    if key in {"hard", "kho", "khó", "expert"}:
        return "kho"
    raise ValueError("Độ khó phải là de, trung_binh hoặc kho.")


def choose_bot_move(
    board: Sequence[Sequence[str]],
    difficulty: str = "trung_binh",
    bot_symbol: str = "O",
    *,
    rng: Optional[random.Random] = None,
    search_depth: int = 2,
    max_candidates: int = 7,
) -> tuple[int, int]:
    """Trả tọa độ hợp lệ; không sửa board đầu vào."""
    validate_board(board)
    level = _normalize_difficulty(difficulty)
    if bot_symbol not in SYMBOLS:
        raise ValueError("Phe Bot phải là 'X' hoặc 'O'.")
    if type(search_depth) is not int or not 1 <= search_depth <= 3:
        raise ValueError("search_depth phải là số nguyên trong khoảng 1..3.")
    if type(max_candidates) is not int or not 1 <= max_candidates <= 12:
        raise ValueError("max_candidates phải là số nguyên trong khoảng 1..12.")
    if _winner_already_on_board(board):
        raise ValueError("Ván cờ đã có người thắng, Bot không được đánh tiếp.")

    working = [list(row) for row in board]
    candidates = _candidate_moves(working)
    if not candidates:
        raise ValueError("Bàn cờ đã đầy, Bot không còn nước đi.")

    bot_wins = _find_immediate_wins(working, bot_symbol, candidates)
    if bot_wins:
        return bot_wins[0]

    opponent = "O" if bot_symbol == "X" else "X"
    opponent_wins = _find_immediate_wins(working, opponent, candidates)
    if len(opponent_wins) == 1:
        return opponent_wins[0]

    if level == "de":
        # Dễ: ngẫu nhiên, nhưng vẫn ưu tiên chặn một nước thắng sắp xảy ra.
        chooser = rng or random
        return chooser.choice(opponent_wins or candidates)

    ranked = _rank_moves(working, bot_symbol, candidates, max_candidates)
    if level == "trung_binh":
        return ranked[0]

    # Hard: tìm sâu hơn. Nếu đối thủ có hai đe dọa thắng tức thời, không thể chặn
    # cả hai bằng một nước; Minimax sẽ chọn phương án có điểm tốt nhất thay vì
    # chặn tùy tiện một đầu và giả vờ đã giải quyết được tình huống.
    best_move = ranked[0]
    best_score = -WIN_SCORE * 2
    alpha, beta = -WIN_SCORE * 2, WIN_SCORE * 2
    for row, col in ranked:
        working[row][col] = bot_symbol
        if check_winner_from_move(working, row, col) == bot_symbol:
            working[row][col] = EMPTY
            return row, col
        score = _minimax_alpha_beta(
            working,
            search_depth,
            alpha,
            beta,
            opponent,
            bot_symbol,
            max_candidates,
        )
        working[row][col] = EMPTY
        if score > best_score:
            best_score = score
            best_move = (row, col)
        alpha = max(alpha, best_score)
        if beta <= alpha:
            break
    return best_move


class BotCaro:
    """Adapter tương thích chữ ký Bot mà XuLyTranDau đang gọi."""

    def __init__(
        self,
        search_depth: int = 2,
        max_candidates: int = 7,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.search_depth = search_depth
        self.max_candidates = max_candidates
        self.rng = rng

    def chon_nuoc_di(
        self, ban_co: Sequence[Sequence[str]], phe_bot: str, cap_do: str = "trung_binh"
    ) -> tuple[int, int]:
        return choose_bot_move(
            ban_co,
            difficulty=cap_do,
            bot_symbol=phe_bot,
            rng=self.rng,
            search_depth=self.search_depth,
            max_candidates=self.max_candidates,
        )


__all__ = ["BotCaro", "choose_bot_move", "check_winner_from_move", "validate_board"]
