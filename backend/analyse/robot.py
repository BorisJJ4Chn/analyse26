from abc import ABC, abstractmethod
from functools import total_ordering
from math import isclose
import json


class statisticsItem(ABC):
    @abstractmethod
    def __init__(self, name: str, m_sort: str = None):
        self.name = name
        self.m_sort = m_sort
    @abstractmethod
    def __dict__(self):
        pass
    
    def sort_key(self, reverse=False):
        """返回用于排序的键值，默认降序"""
        raise NotImplementedError

@total_ordering
class valueItem(statisticsItem):
    def __init__(self, name: str, m_sort: str = None):
        super().__init__(name)
        self.value: int | float = 0
        self.of_match: str = None
        self.m_sort = m_sort
    
    @property
    def __dict__(self):
        return {self.name: {"value": round(self.value, 2), "of_match": self.of_match, "type": "valueItem"}}

    def __lt__(self, other):
        if isinstance(other, (int, float)):
            return self.value < other
        if isinstance(other, fracItem):
            return self.value < other.value
        raise TypeError("valueItem can only compare with other valueItem")

    def __eq__(self, other):
        if isinstance(other, (int, float)):
            return isclose(self.value, other)
        if isinstance(other, fracItem):
            return isclose(self.value, other.value)
        raise TypeError("valueItem can only compare with other valueItem")
    
    def sort_key(self, reverse=False):
        return -self.value if not reverse else self.value

class valueItemGroup(statisticsItem):
    def __init__(self, name: str, items: tuple[valueItem, ...]):
        super().__init__(name)
        self.items = items
    
    @property
    def __dict__(self):
        value = dict()
        for item in self.items:
            value.update(item.__dict__)
        return {self.name: value}
    
    def sort_key(self, reverse=False):
        # 对于group类型，返回第一个item的排序键
        if self.items:
            return self.items[0].sort_key(reverse)
        return 0

@total_ordering
class fracItem(statisticsItem):
    def __init__(self, name: str, m_sort: str = None):
        super().__init__(name, m_sort)
        self.numerator: int | float = 0
        self.denominator: int | float = 0
        self.of_match: str = None

    @property
    def __dict__(self):
        return {self.name: {"numerator": round(self.numerator, 2), "denominator": round(self.denominator, 2), "of_match": self.of_match, "type": "fracItem"}}

    def __lt__(self, other):
        if isinstance(other, (int, float)):
            return self.numerator / self.denominator < other
        if isinstance(other, fracItem):
            return self.numerator / self.denominator < other.numerator / other.denominator
        raise TypeError("fracItem can only compare with other fracItem")

    def __eq__(self, other):
        if isinstance(other, (int, float)):
            return isclose(self.numerator / self.denominator, other)
        if isinstance(other, fracItem):
            return isclose(self.numerator * other.denominator, other.numerator * self.denominator)
        raise TypeError("fracItem can only compare with other fracItem")
    
    def sort_key(self, reverse=False):
        if self.denominator == 0:
            return -float('inf') if not reverse else float('inf')
        value = self.numerator / self.denominator
        return -value if not reverse else value

class fracItemGroup(statisticsItem):
    def __init__(self, name: str, items: tuple[fracItem, ...]):
        super().__init__(name)
        self.items = items
    
    @property
    def __dict__(self):
        value = dict()
        for item in self.items:
            value.update(item.__dict__)
        return {self.name: value}
    
    def sort_key(self, reverse=False):
        # 对于group类型，返回第一个item的排序键
        if self.items:
            return self.items[0].sort_key(reverse)
        return 0

@total_ordering
class percentageItem(statisticsItem):
    def __init__(self, name: str, m_sort: str = None):
        super().__init__(name)
        self.value: int | float = 0
        self.of_match: str = None
        self.m_sort = m_sort
    
    @property
    def __dict__(self):
        return {self.name: {"value": round(self.value * 100, 2), "of_match": self.of_match, "type": "percentage"}}
    
    def __lt__(self, other):
        if isinstance(other, (int, float)):
            return self.value < other
        if isinstance(other, percentageItem):
            return self.value < other.value
        raise TypeError("percentageItem can only compare with other percentageItem")
    
    def __eq__(self, other):
        if isinstance(other, (int, float)):
            return isclose(self.value, other)
        if isinstance(other, percentageItem):
            return isclose(self.value, other.value)
        raise TypeError("percentageItem can only compare with other percentageItem")
    
    def sort_key(self, reverse=False):
        return -self.value if not reverse else self.value

class percentageItemGroup(statisticsItem):
    def __init__(self, name: str, items: tuple[percentageItem, ...]):
        super().__init__(name)
        self.items = items
    
    @property
    def __dict__(self):
        value = dict()
        for item in self.items:
            value.update(item.__dict__)
        return {self.name: value}
    
    def sort_key(self, reverse=False):
        # 对于group类型，返回第一个item的排序键
        if self.items:
            return self.items[0].sort_key(reverse)
        return 0

class rangeItem(statisticsItem):
    def __init__(self, name: str):
        super().__init__(name)
        self.start: int | float = 0
        self.end: int | float = 0
        self.start_of_match: str = None
        self.end_of_match: str = None
    
    @property
    def __dict__(self):
        return {self.name: {"start": round(self.start, 2), "end": round(self.end, 2), "start_of_match": self.start_of_match, "end_of_match": self.end_of_match, "type": "rangeItem"}}
    
    def sort_key(self, reverse=False):
        return -self.start if not reverse else self.start


class Robot:
    def __init__(self, of_team: int):

        self.team_number = of_team

        # self.shoot_cycle_length_sum = valueItem("得分cycle总时长")
        # self.num_shoot_cycles = valueItem("得分cycle总数")
        # self.medium_shoot_cycle_time = valueItem("得分cycle时长中位数", "inc")
        # self.eps = fracItem("EPS")
        self.num_auto_win = fracItem("自动获胜场数")
        self.num_auto_climb_success_group = fracItemGroup("自动爬升成功次数", (
            fracItem("左"),
            fracItem("中"),
            fracItem("右")
        ))
        self.num_teleop_climb_success_low_group = fracItemGroup("手动低杆成功次数", (
            fracItem("左"),
            fracItem("中"),
            fracItem("右")
        ))
        self.num_teleop_climb_success_mid_group = fracItemGroup("手动中杆成功次数", (
            fracItem("左"),
            fracItem("中"),
            fracItem("右")
        ))
        self.num_teleop_climb_success_high_group = fracItemGroup("手动高杆成功次数", (
            fracItem("左"),
            fracItem("中"),
            fracItem("右")
        ))
        self.min_first_auto_mid_collect_time = valueItem("自动最早碰中场堆时间", "inc")
        self.num_auto_collect_mid = fracItem("自动中场吸球次数")
        # self.first_auto_shoot_time = rangeItem("自动最早射球时间区间")
        self.set_out_position = valueItemGroup("起步位置", (
            valueItem("左洞"),
            valueItem("左坡"),
            valueItem("Hub"),
            valueItem("右坡"),
            valueItem("右洞")
        ))
        self.preload_counts = valueItemGroup("preload情况", (
            valueItem("没射"),
            valueItem("射丢"),
            valueItem("全进")
        ))
        self.auto_first_collect_ball_position = valueItemGroup("自动首次吸球位置", (
            valueItem("中切"),
            valueItem("边切"),
            valueItem("球阵角"),
            valueItem("DEPOT"),
            valueItem("OUTPOST"),
            valueItem('任意'),
            valueItem("无")
        ))
        # self.num_win10_shoot = fracItem("Win10射球次数")
        # self.lose35_first_shoot_time_medium = valueItem("Lose35首次射球时间中位数", "inc")
        # self.long_active_first_shoot_time_medium = valueItem("长Active首次射球时间中位数", "inc")
        # self.long_active_second_shoot_time_medium = valueItem("长Active第二次射球时间中位数", "inc")
        # self.long_active_have_second_shoot = fracItem("长Active有第二次射球次数")
        # self.num_active_final_three_seconds_shoot = fracItem("Active压哨射球次数")
        # self.ball_source = percentageItemGroup("球源占比", (
        #     percentageItem("中场"),
        #     percentageItem("家内"),
        #     percentageItem("接人")
        # ))
        # self.shuttle_out_path = percentageItemGroup("出家路径占比", (
        #     percentageItem("无"),
        #     percentageItem("洞"),
        #     percentageItem("坡")
        # ))
        # self.shuttle_back_path = percentageItemGroup("回家路径占比", (
        #     percentageItem("无"),
        #     percentageItem("洞"),
        #     percentageItem("坡")
        # ))
        # self.moving_shoot = percentageItem("跑打占比")
        # self.defended_shoot = percentageItem("被防守占比")
        # self.defended_cycle_length_medium = fracItem("被防守cycle时长中位数/cycle时长中位数", "inc")
        # self.max_num_defended_cycle = valueItem("被防守cycle最大次数")

        
        self.avg_wall_post_count = valueItem("平均贴围栏/墙出手")
        self.max_wall_post_count = valueItem("最大贴围栏/墙出手")
        self.avg_tower_approach_count = valueItem("平均靠塔出手")
        self.max_tower_approach_count = valueItem("最大靠塔出手")
        self.avg_empty_ground_count = valueItem("平均空地出手")
        self.max_empty_ground_count = valueItem("最大空地出手")
        self.avg_hub_count = valueItem("平均hub下出手")
        self.max_hub_count = valueItem("最大hub下出手")
        self.avg_push_home_count = valueItem("平均推球回家次数")
        self.max_push_home_count = valueItem("最大推球回家次数")
        self.avg_push_outpost_count = valueItem("平均推球进outpost次数")
        self.max_push_outpost_count = valueItem("最大推球进outpost次数")
        self.avg_block_count = valueItem("平均阻挡路线/pin次数")
        self.max_block_count = valueItem("最大阻挡路线/pin次数")
        self.avg_strike_opponent_count = valueItem("平均冲撞射球次数")
        self.max_strike_opponent_count = valueItem("最大冲撞射球次数")
        # self.avg_normal_foul_count = valueItem("平均普通犯规次数")
        # self.max_normal_foul_count = valueItem("最大普通犯规次数")
        # self.avg_tech_foul_count = valueItem("平均技术犯规次数")
        # self.max_tech_foul_count = valueItem("最大技术犯规次数")
        self.avg_mid_dribble_count = valueItem("平均中场运球次数")
        self.max_mid_dribble_count = valueItem("最大中场运球次数")
        self.avg_front_dribble_count = valueItem("平均前场运球次数")
        self.max_front_dribble_count = valueItem("最大前场运球次数")
    
    def __str__(self) -> str:
        ret = {"队号": self.team_number}
        for v in self.__dict__.values():
            if isinstance(v, statisticsItem):
                ret |= v.__dict__
        return json.dumps(ret, ensure_ascii=False, indent=4)
    
    @classmethod
    def get_schema(cls):
        """返回Robot类的schema，包含所有统计项名称和默认排序方式"""
        robot = cls(0)
        schema = []
        for v in robot.__dict__.values():
            if isinstance(v, statisticsItem):
                # 默认排序方式：降序
                schema.append({
                    'name': v.name,
                    'default_sort': v.m_sort if v.m_sort else 'dec'
                })
        return schema
                