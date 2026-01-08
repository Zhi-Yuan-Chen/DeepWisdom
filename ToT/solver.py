import operator
import heapq  # 用于实现优先队列 (Best-First Search)
from typing import List, Optional, Any, Callable, Set, Tuple
from dataclasses import dataclass, field
from collections import deque

# ==========================================
# 核心数据结构
# ==========================================

@dataclass(order=True)
class ThoughtNode:
    """
    思维树节点
    包含状态、评分、父节点引用。
    """
    # 评分 (用于优先队列排序，权重高者优先)
    # 注意：为了配合 dataclass 的 order=True，我们将 score 放在第一位
    # 但 Python 的 heapq 是小顶堆，所以如果要分高优先，存储时通常存 -score
    score: float 
    
    # 这里的 field(compare=False) 表示比较节点大小时忽略 state 和 parent
    state: List[Tuple[float, str]] = field(compare=False)
    parent: Optional['ThoughtNode'] = field(default=None, compare=False)
    
    # 记录该节点产生时的操作描述（调试用）
    operation: str = field(default="", compare=False)

class TreeOfThoughts:
    """
    Tree of Thoughts (ToT) 通用框架
    实现了四种搜索策略：BFS, DFS, Best-First, Beam Search
    """
    def __init__(
        self,
        thought_generator: Callable,
        state_evaluator: Callable,
        goal_checker: Callable,
        strategy: str = 'bfs',
        beam_width: int = 5  # Beam Search 专用的宽度参数
    ):
        """
        初始化 ToT 框架
        :param thought_generator: 生成下一层状态的函数
        :param state_evaluator: 状态打分函数 (0-1)
        :param goal_checker: 目标检测函数
        :param strategy: 'bfs', 'dfs', 'best_first', 'beam'
        :param beam_width: 仅当 strategy='beam' 时生效，每层保留的最优节点数
        """
        self.thought_generator = thought_generator
        self.state_evaluator = state_evaluator
        self.goal_checker = goal_checker
        self.strategy = strategy
        self.beam_width = beam_width
        self.visited: Set[str] = set()

    def _get_state_key(self, state: List[Tuple[float, str]]) -> str:
        """生成状态指纹，用于去重 (忽略顺序，只看数值)"""
        values = sorted([round(x[0], 5) for x in state])
        return "_".join(map(str, values))

    def search(self, initial_state: Any) -> Optional[ThoughtNode]:
        """执行搜索的主入口，根据策略分发"""
        # 初始化根节点
        root = ThoughtNode(
            state=initial_state, 
            score=self.state_evaluator(initial_state)
        )
        
        self.visited.clear()
        self.visited.add(self._get_state_key(initial_state))

        if self.strategy == 'bfs':
            return self._bfs(root)
        elif self.strategy == 'dfs':
            return self._dfs(root)
        elif self.strategy == 'best_first':
            return self._best_first(root)
        elif self.strategy == 'beam':
            return self._beam_search(root)
        else:
            raise ValueError(f"Unknown strategy: {self.strategy}")

    # ----------------------------------------------------------------
    # 策略 1: BFS (广度优先)
    # 特点: 层层推进，能找到步骤最少的解。
    # ----------------------------------------------------------------
    def _bfs(self, root: ThoughtNode) -> Optional[ThoughtNode]:
        queue = deque([root])

        while queue:
            current = queue.popleft()

            if self.goal_checker(current.state):
                return current

            # 简单的剪枝：如果分数极低（判定为死局），就不展
            if current.score == 0.0 and len(current.state) == 1:
                continue

            # 扩展子节点
            next_states = self.thought_generator(current.state)
            for state in next_states:
                key = self._get_state_key(state)
                if key not in self.visited:
                    self.visited.add(key)
                    new_node = ThoughtNode(
                        state=state,
                        score=self.state_evaluator(state),
                        parent=current
                    )
                    queue.append(new_node)
        return None

    # ----------------------------------------------------------------
    # 策略 2: DFS (深度优先)
    # 特点: 一条道走到黑，节省内存，但解的步骤可能很长。
    # ----------------------------------------------------------------
    def _dfs(self, root: ThoughtNode) -> Optional[ThoughtNode]:
        stack = [root]

        while stack:
            current = stack.pop()

            if self.goal_checker(current.state):
                return current
            
            if current.score == 0.0 and len(current.state) == 1:
                continue

            next_states = self.thought_generator(current.state)
            
            # 倒序压栈，保持正常的处理顺序
            for state in reversed(next_states):
                key = self._get_state_key(state)
                if key not in self.visited:
                    self.visited.add(key)
                    new_node = ThoughtNode(
                        state=state,
                        score=self.state_evaluator(state), # DFS 其实不太依赖分数，除非用于剪枝
                        parent=current
                    )
                    stack.append(new_node)
        return None

    # ----------------------------------------------------------------
    # 策略 3: Best-First Search (最佳优先/贪婪搜索)
    # 特点: 总是优先扩展当前评分最高的节点。需要 Priority Queue。
    # ----------------------------------------------------------------
    def _best_first(self, root: ThoughtNode) -> Optional[ThoughtNode]:
        # Python 的 heapq 是最小堆（pop出最小的）。
        # 为了每次 pop 出分数最高的，我们存储 (-score, unique_id, node)
        # 这里的 id(node) 是为了防止分数相同时比较 node 对象出错
        priority_queue = []
        heapq.heappush(priority_queue, (-root.score, id(root), root))

        while priority_queue:
            # 取出当前分数最高的节点（负数最小 = 正数最大）
            _, _, current = heapq.heappop(priority_queue)

            if self.goal_checker(current.state):
                return current

            # 剪枝
            if current.score == 0.0 and len(current.state) == 1:
                continue

            next_states = self.thought_generator(current.state)
            for state in next_states:
                key = self._get_state_key(state)
                if key not in self.visited:
                    self.visited.add(key)
                    score = self.state_evaluator(state)
                    new_node = ThoughtNode(state=state, score=score, parent=current)
                    # 再次推入优先队列
                    heapq.heappush(priority_queue, (-score, id(new_node), new_node))
        return None

    # ----------------------------------------------------------------
    # 策略 4: Beam Search (集束搜索)
    # 特点: 限制宽度的 BFS。每一层只保留分数最高的 K 个节点，其余丢弃。
    # ----------------------------------------------------------------
    def _beam_search(self, root: ThoughtNode) -> Optional[ThoughtNode]:
        # 当前层的候选节点列表
        current_level = [root]

        # 当还有节点需要处理时
        while current_level:
            next_level_candidates = []

            # 1. 遍历当前层的所有节点
            for node in current_level:
                if self.goal_checker(node.state):
                    return node
                
                # 扩展子节点
                next_states = self.thought_generator(node.state)
                for state in next_states:
                    key = self._get_state_key(state)
                    # Beam Search 的 visited 有时是层内去重，这里做全局去重更安全
                    if key not in self.visited:
                        self.visited.add(key)
                        score = self.state_evaluator(state)
                        new_node = ThoughtNode(state=state, score=score, parent=node)
                        next_level_candidates.append(new_node)

            # 2. 如果没有生成任何新节点，说明搜索结束
            if not next_level_candidates:
                break

            # 3. 核心逻辑：按分数排序，只取前 k 个 (beam_width)
            # key 指定按 score 降序排
            next_level_candidates.sort(key=lambda x: x.score, reverse=True)
            
            # 切片，保留最好的 k 个进入下一轮循环
            current_level = next_level_candidates[:self.beam_width]
            
        return None


class Point24Solver:
    """24点求解器"""
    def __init__(self, strategy='bfs', beam_width=5):
        self.tot = TreeOfThoughts(
            thought_generator=self._generate_thoughts,
            state_evaluator=self._evaluate_state,
            goal_checker=self._check_goal,
            strategy=strategy,
            beam_width=beam_width
        )

    def _generate_thoughts(self, current_state: List[Tuple[float, str]]) -> List[List[Tuple[float, str]]]:
        """生成下一步的所有可能状态 (四则运算组合)"""
        thoughts = []
        n = len(current_state)
        if n < 2: return []

        for i in range(n):
            for j in range(n):
                if i == j: continue
                val1, exp1 = current_state[i]
                val2, exp2 = current_state[j]
                remaining = [current_state[k] for k in range(n) if k != i and k != j]

                # 加法 (去重: i < j)
                if i < j:
                    thoughts.append(remaining + [(val1 + val2, f"({exp1} + {exp2})")])
                
                # 乘法 (去重: i < j)
                if i < j:
                    thoughts.append(remaining + [(val1 * val2, f"({exp1} * {exp2})")])
                
                # 减法 (必须双向)
                thoughts.append(remaining + [(val1 - val2, f"({exp1} - {exp2})")])
                
                # 除法 (防止分母为0)
                if abs(val2) > 1e-6:
                    thoughts.append(remaining + [(val1 / val2, f"({exp1} / {exp2})")])
        return thoughts

    def _evaluate_state(self, state: List[Tuple[float, str]]) -> float:
        """
        评估函数：对 Best-First 和 Beam Search 至关重要
        """
        # 1. 如果找到解，分数最高
        if len(state) == 1:
            return 1.0 if abs(state[0][0] - 24.0) < 1e-6 else 0.0
        
        # 2. 启发式评分
        score = 0.5 # 基础分
        
        # 策略A: 奖励整数 (计算过程产生整数通常更容易接近解)
        all_integers = all(abs(v - round(v)) < 1e-6 for v, _ in state)
        if all_integers: score += 0.1

        # 策略B: 奖励24的因子 (仅针对整数)
        for val, _ in state:
            if abs(val) > 1e-6 and abs(val - round(val)) < 1e-6:
                v_int = int(round(val))
                if 24 % v_int == 0:
                    score += 0.2 # 强奖励因子
                    break # 加一次就行
        
        return score

    def _check_goal(self, state: List[Tuple[float, str]]) -> bool:
        return len(state) == 1 and abs(state[0][0] - 24.0) < 1e-6

    def solve(self, numbers: List[int]) -> Optional[str]:
        initial_state = [(float(x), str(x)) for x in numbers]
        result_node = self.tot.search(initial_state)
        
        if result_node:
            expr = result_node.state[0][1]
            if expr.startswith('(') and expr.endswith(')'):
                expr = expr[1:-1]
            return f"{expr} = 24"
        return None