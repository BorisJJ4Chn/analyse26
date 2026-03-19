import os
import json
import statistics
from typing import Iterable, Literal
from robot import Robot
from robot_pre import RobotPre


def m_median(data: Iterable[int | float], default: None = None):
    data = list(data)
    if not len(data):
        return default
    return statistics.median(data)


class StateManager:
    def __init__(self, info, processed):
        """
        info: raw info and others in behaviors
        processed: processed actions in behaviors
        """
        self.info = info
        self.actions = processed
        self.win_auto: bool = self.info['auto_winner'] == self.info['alliance'] if 'auto_winner' in self.info else False
        self.set_off_position: Literal['left_trench', 'left_bump', 'hub', 'right_bump', 'right_trench'] = self.info.get('start_position', 'hub')
        self.preload_status: Literal['nope', 'some', 'all'] = self.info.get('preload', 'nope')

    def nextActions(self):
        _action_idx = -1
        while True:
            _action_idx += 1
            if _action_idx >= len(self.actions):
                return
            yield self.actions[_action_idx], *self.getStage(self.actions[_action_idx]['timestamp'])
    def getStage(self, timestamp: int):
        if self.win_auto:
            if timestamp <= 23000:
                return 'auto', 0
            elif timestamp <= 33000:
                return 'win10', 23000
            elif timestamp <= 58000:
                return 'inactive1', 33000
            elif timestamp <= 83000:
                return 'active1', 58000
            elif timestamp <= 108000:
                return 'inactive2', 83000
            else:
                return 'active2', 108000
        else:
            if timestamp <= 23000:
                return 'auto', 0
            elif timestamp <= 58000:
                return 'lose35', 23000
            elif timestamp <= 83000:
                return 'inactive1', 58000
            elif timestamp <= 108000:
                return 'active1', 83000
            elif timestamp <= 133000:
                return 'inactive2', 108000
            else:
                return 'active2', 133000

class IntermediateData:
    """
    中间数据，单个机器的单场比赛
    """
    def __init__(self):
        # self.shoot_cycle_times: list[tuple[float, float, str, bool, bool, float]] = [] # 开始，结束，阶段，是否移动，是否防守，阶段开始时间
        self.auto_win: bool = None
        self.auto_climb: tuple[bool, Literal['left', 'mid', 'right'], float] = None
        self.teleop_climb: tuple[bool, Literal['left', 'mid', 'right'], Literal['low', 'mid', 'high'], float] = None
        self.collect_ball_actions: list[tuple[Literal['depot', 'mid', 'outpost', 'edge', 'corner'], float, str]] = []
        # self.win10_shoot: list[tuple[float, float, str]] = []
        # self.lose35_shoot: list[tuple[float, float, str]] = []
        # self.long_active_shoot: list[tuple[float, float, str]] = []
        # self.active_final_three_seconds_shoot: list[float] = []
        self.set_off_position: str = None
        self.preload_status: str = None
        # self.shuttles: list[tuple[tuple[int, int], tuple[int, int]]] = []
        self.wall_post_count: int = 0
        self.tower_approach_count: int = 0
        self.empty_ground_count: int = 0
        self.hub_count: int = 0
        self.push_home_count: int = 0
        self.push_outpost_count: int = 0
        self.block_count: int = 0
        self.strike_opponent_count: int = 0
        # self.normal_foul_count: int = 0
        # self.tech_foul_count: int = 0
        self.mid_dribble_count: int = 0
        self.front_dribble_count: int = 0

class Analyst:
    def __init__(self, conditions: dict[str, list]):
        self.robots: dict[int, Robot] = {}
        self.intermediate_data: dict[int, dict[str, IntermediateData]] = {}
        self.conditions = conditions
        for robot_id in self.conditions['robot_ids']:
            self.robots[robot_id] = Robot(robot_id)
            self.intermediate_data[robot_id] = {}

    def run(self):
        data_path = os.path.abspath("data/raw")
        version_of = {}
        for owner in os.listdir(data_path):
            if owner in self.conditions['users']:
                for file in os.listdir(f"{data_path}/{owner}"):
                    if file.endswith(".json")\
                            and any(file.find(str(robot_id)) != -1 for robot_id in self.conditions['robot_ids'])\
                            and any(file.find(region) != -1 for region in self.conditions['regions'])\
                            and any(file.find(match_type[0]) != -1 for match_type in self.conditions['match_types']):
                        with open(f"{data_path}/{owner}/{file}", 'r') as f:
                            data = json.load(f)
                        match = '_'.join(file.split(".")[0].split('_')[:3])
                        version = file.split(".")[0].split("_")[3]
                        if not match in version_of:
                            version_of[match] = version
                        elif version > version_of[match]:
                            continue
                        self.analyse(data)
        self.after()
        # for robot in self.robots.values():
        #     print(robot.__str__())

    def analyse(self, data):
        robot_id = data['info']['team_number']
        robot_intermediate = self.intermediate_data[robot_id][f"{data['info']['match_type']}{data['info']['match_number']}"] = IntermediateData()
        pre = RobotPre()
        pre.process(data['behaviors']['actions'])

        manager = StateManager(data['info'] | {k: v for k, v in data['behaviors'].items() if not k in ('actions', 'counters')}, pre.processed)

        robot_intermediate.auto_win = manager.win_auto
        robot_intermediate.set_off_position = manager.set_off_position
        robot_intermediate.preload_status = manager.preload_status

        if 'counters' in data['behaviors']:
            robot_intermediate.wall_post_count = data['behaviors']['counters'].get('wall_post_count', 0)
            robot_intermediate.tower_approach_count = data['behaviors']['counters'].get('tower_approach_count', 0)
            robot_intermediate.empty_ground_count = data['behaviors']['counters'].get('empty_ground_count', 0)
            robot_intermediate.hub_count = data['behaviors']['counters'].get('hub_count', 0)
            robot_intermediate.push_home_count = data['behaviors']['counters']['push_home_count']
            robot_intermediate.push_outpost_count = data['behaviors']['counters']['push_outpost_count']
            robot_intermediate.block_count = data['behaviors']['counters']['block_count']
            robot_intermediate.strike_opponent_count = data['behaviors']['counters']['strike_opponent_count']
            # robot_intermediate.normal_foul_count = data['behaviors']['counters']['normal_foul_count']
            # robot_intermediate.tech_foul_count = data['behaviors']['counters']['tech_foul_count']
            robot_intermediate.mid_dribble_count = data['behaviors']['counters']['mid_dribble_count']
            robot_intermediate.front_dribble_count = data['behaviors']['counters']['front_dribble_count']
        else:
            robot_intermediate.push_home_count = 0
            robot_intermediate.push_outpost_count = 0
            robot_intermediate.block_count = 0
            robot_intermediate.strike_opponent_count = 0
            # robot_intermediate.normal_foul_count = 0
            # robot_intermediate.tech_foul_count = 0
            robot_intermediate.mid_dribble_count = 0
            robot_intermediate.front_dribble_count = 0

        shuttles = [[0, 0], [0, 0]]
        _ = {'trench': 0, 'bump': 1, 'out': 0, 'back': 1}

        for item, stage, stage_start_time in manager.nextActions():
            # if item['type'] == 'release_ball':
            #     robot_intermediate.shoot_cycle_times.append(
            #         (item['last_timestamp'] / 1000.0,
            #         item['timestamp'] / 1000.0,
            #         stage,
            #         item.get('moving', False) in (True, 'True', 'true'),
            #         item.get('defended', False) in (True, 'True', 'true'),
            #         stage_start_time / 1000.0)
            #     )
            #     if stage == 'win10':
            #         robot_intermediate.win10_shoot.append((item['timestamp'] / 1000.0, stage_start_time / 1000.0, stage))
            #     else:
            #         robot_intermediate.long_active_shoot.append((item['timestamp'] / 1000.0, stage_start_time / 1000.0, stage))
            #     if stage == 'lose35':
            #         robot_intermediate.lose35_shoot.append((item['timestamp'] / 1000.0, stage_start_time / 1000.0, stage))
            #     if robot_intermediate.auto_win:
            #         if 30000 <= item['timestamp'] <= 33000 or 80000 <= item['timestamp'] <= 83000:
            #             robot_intermediate.active_final_three_seconds_shoot.append(item['timestamp'] / 1000.0)
            #     else:
            #         if 55000 <= item['timestamp'] <= 58000 or 105000 <= item['timestamp'] <= 108000:
            #             robot_intermediate.active_final_three_seconds_shoot.append(item['timestamp'] / 1000.0)
            #     robot_intermediate.shuttles.append((shuttles[0], shuttles[1]))
            #     shuttles = [[0, 0], [0, 0]]
            if item['type'] == 'climb':
                print(robot_id, item['success'])
                if stage == 'auto':
                    robot_intermediate.auto_climb = (item['success'], item['position'], (item['timestamp'] - item['last_timestamp']) / 1000.0)
                else: 
                    robot_intermediate.teleop_climb = (item['success'], item['position'], item['height'], (item['timestamp'] - item['last_timestamp']) / 1000.0)
            if item['type'] == 'collect_ball':
                robot_intermediate.collect_ball_actions.append((item['precise'] if item.get('precise') else item.get('position', 'mid'), item['timestamp'] / 1000.0, stage))
            # if item['type'] == 'shuttle':
            #     shuttles[_[item['direction']]][_[item['position']]] += 1

    def after(self):
        for robot_id in self.conditions['robot_ids']:
            robot_intermediates = self.intermediate_data[robot_id]
            robot = self.robots[robot_id]

            # all_cycle_times = (*[cycle[1] - max(cycle[0], cycle[5]) for intermediate in robot_intermediates.values() for cycle in intermediate.shoot_cycle_times],)
            # robot.shoot_cycle_length_sum.value = sum(all_cycle_times)
            # robot.num_shoot_cycles.value = len(all_cycle_times)
            # robot.medium_shoot_cycle_time.value = m_median(all_cycle_times, 0)
            robot.num_auto_win.numerator = sum(intermediate.auto_win for intermediate in robot_intermediates.values())
            robot.num_auto_win.denominator = len(robot_intermediates)
            _ = {'left': 0, 'mid': 1, 'right': 2}
            for intermediate in robot_intermediates.values():
                if intermediate.auto_climb:
                    robot.num_auto_climb_success_group.items[_[intermediate.auto_climb[1]]].numerator += intermediate.auto_climb[0]
                    robot.num_auto_climb_success_group.items[_[intermediate.auto_climb[1]]].denominator += 1
            __ = {'low': robot.num_teleop_climb_success_low_group, 'mid': robot.num_teleop_climb_success_mid_group, 'high': robot.num_teleop_climb_success_high_group}
            for intermediate in robot_intermediates.values():
                if intermediate.teleop_climb:
                    __[intermediate.teleop_climb[2]].items[_[intermediate.teleop_climb[1]]].numerator += intermediate.teleop_climb[0]
                    __[intermediate.teleop_climb[2]].items[_[intermediate.teleop_climb[1]]].denominator += 1
            robot.min_first_auto_mid_collect_time.of_match, robot.min_first_auto_mid_collect_time.value = min(((match, intermediate.collect_ball_actions[0][1]) for (match, intermediate) in robot_intermediates.items() if intermediate.collect_ball_actions and intermediate.collect_ball_actions[0][2] == 'auto'), key=lambda x: x[1], default=('', 0))
            robot.num_auto_collect_mid.numerator = sum(any(action[2] == 'auto' for action in intermediate.collect_ball_actions) for intermediate in robot_intermediates.values())
            robot.num_auto_collect_mid.denominator = len(robot_intermediates)
            # _mn, _mnid, _mx, _mxid = 1e18, None, -1e18, None
            # for match, intermediate in robot_intermediates.items():
            #     if not intermediate.shoot_cycle_times:
            #         continue
            #     if intermediate.shoot_cycle_times[0][1] > 23.0:
            #         continue
            #     if not _mnid or _mn > intermediate.shoot_cycle_times[0][1]:
            #         _mn, _mnid = intermediate.shoot_cycle_times[0][1], match
            #     if not _mxid or _mx < intermediate.shoot_cycle_times[0][1]:
            #         _mx, _mxid = intermediate.shoot_cycle_times[0][1], match
            # robot.first_auto_shoot_time.start, robot.first_auto_shoot_time.start_of_match = _mn, _mnid
            # robot.first_auto_shoot_time.end, robot.first_auto_shoot_time.end_of_match = _mx, _mxid
            _ = {"left_trench": 0, "left_bump": 1, "hub": 2, "right_bump": 3, "right_trench": 4}
            __ = {"nope": 0, "some": 1, "all": 2}
            ___ = {"mid": 0, "edge": 1, "corner": 2, "depot": 3, "outpost": 4, "other": 5}
            for intermediate in robot_intermediates.values():
                robot.set_out_position.items[_[intermediate.set_off_position]].value += 1
                robot.preload_counts.items[__[intermediate.preload_status]].value += 1
                robot.auto_first_collect_ball_position.items[___[intermediate.collect_ball_actions[0][0]] if intermediate.collect_ball_actions and intermediate.collect_ball_actions[0][2] == 'auto' else 6].value += 1
            # robot.num_win10_shoot.numerator = sum(len(intermediate.win10_shoot) for intermediate in robot_intermediates.values())
            # robot.num_win10_shoot.denominator = sum(len(intermediate.win10_shoot) > 0 for intermediate in robot_intermediates.values())
            # _ = []
            # __ = []
            # ___ = []
            # for intermediate in robot_intermediates.values():
            #     lose35_have_first_shoot_stage = set()
            #     for i in range(1, len(intermediate.lose35_shoot)):
            #         if intermediate.lose35_shoot[i][2] in lose35_have_first_shoot_stage:
            #             lose35_have_first_shoot_stage.add(intermediate.lose35_shoot[i][2])
            #             _.append(intermediate.lose35_shoot[i][0] - intermediate.lose35_shoot[i][1])
            #     long_active_have_first_shoot_stage = set()
            #     long_active_have_second_shoot_stage = set()
            #     for i in range(len(intermediate.long_active_shoot)):
            #         if intermediate.long_active_shoot[i][2] not in long_active_have_first_shoot_stage:
            #             long_active_have_first_shoot_stage.add(intermediate.long_active_shoot[i][2])
            #             __.append(intermediate.long_active_shoot[i][0] - intermediate.long_active_shoot[i][1])
            #         if i > 0 and intermediate.long_active_shoot[i][2] == intermediate.long_active_shoot[i - 1][2] and not intermediate.long_active_shoot[i][2] in long_active_have_second_shoot_stage:
            #             robot.long_active_have_second_shoot.numerator += 1
            #             long_active_have_second_shoot_stage.add(intermediate.long_active_shoot[i][2])
            #             ___.append(intermediate.long_active_shoot[i][0] - intermediate.long_active_shoot[i][1])
            # robot.lose35_first_shoot_time_medium.value = m_median(_, 0)
            # robot.long_active_first_shoot_time_medium.value = m_median(__, 0)
            # robot.long_active_second_shoot_time_medium.value = m_median(___, 0)
            # robot.long_active_have_second_shoot.denominator = sum(3 if intermediate.auto_win else 4 for intermediate in robot_intermediates.values())
            # robot.num_active_final_three_seconds_shoot.numerator = sum(len(intermediate.active_final_three_seconds_shoot) for intermediate in robot_intermediates.values())
            # robot.num_active_final_three_seconds_shoot.denominator = sum(3 if intermediate.auto_win else 4 for intermediate in robot_intermediates.values())
            # _ = {'mid': 0, 'depot': 1, 'outpost': 2, 'edge': 0, 'corner': 0, 'other': 1}
            # __ = [0, 0, 0]
            # for intermediate in robot_intermediates.values():
            #     for action in intermediate.collect_ball_actions:
            #         __[_[action[0]]] += 1
            # for i in range(3):
            #     robot.ball_source.items[i].value = __[i] / sum(__) if sum(__) else 0
            # _ = {'trench': 1, 'bump': 2}
            # __ = [0, 0, 0]
            # for intermediate in robot_intermediates.values():
            #     __[0] += sum(len(shuttle[0]) == 0 for shuttle in intermediate.shuttles)
            #     __[1] += sum(shuttle[0][0] for shuttle in intermediate.shuttles)
            #     __[2] += sum(shuttle[0][1] for shuttle in intermediate.shuttles)
            # robot.shuttle_out_path.items[0].value = __[0] / sum(__) if sum(__) else 0
            # robot.shuttle_out_path.items[1].value = __[1] / sum(__) if sum(__) else 0
            # robot.shuttle_out_path.items[2].value = __[2] / sum(__) if sum(__) else 0
            # for intermediate in robot_intermediates.values():
            #     __[0] += sum(len(shuttle[1]) == 0 for shuttle in intermediate.shuttles)
            #     __[1] += sum(shuttle[1][0] for shuttle in intermediate.shuttles)
            #     __[2] += sum(shuttle[1][1] for shuttle in intermediate.shuttles)
            # robot.shuttle_back_path.items[0].value = __[0] / sum(__) if sum(__) else 0
            # robot.shuttle_back_path.items[1].value = __[1] / sum(__) if sum(__) else 0
            # robot.shuttle_back_path.items[2].value = __[2] / sum(__) if sum(__) else 0
            # robot.moving_shoot.value = sum(cycle[3] for intermediate in robot_intermediates.values() for cycle in intermediate.shoot_cycle_times) / robot.num_shoot_cycles.value if robot.num_shoot_cycles.value else 0
            # robot.defended_shoot.value = sum(cycle[4] for intermediate in robot_intermediates.values() for cycle in intermediate.shoot_cycle_times) / robot.num_shoot_cycles.value if robot.num_shoot_cycles.value else 0
            # robot.defended_cycle_length_medium.numerator = m_median((cycle[1] - cycle[0] for intermediate in robot_intermediates.values() for cycle in intermediate.shoot_cycle_times if cycle[4]), 0)
            # robot.defended_cycle_length_medium.denominator = robot.medium_shoot_cycle_time.value
            # robot.max_num_defended_cycle.value, robot.max_num_defended_cycle.of_match = max(((sum(cycle[4] for cycle in intermediate.shoot_cycle_times), match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            
            
            robot.avg_wall_post_count.value = sum(intermediate.wall_post_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_wall_post_count.value, robot.max_wall_post_count.of_match = max(((intermediate.wall_post_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_tower_approach_count.value = sum(intermediate.tower_approach_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.avg_tower_approach_count.value = sum(intermediate.tower_approach_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_tower_approach_count.value, robot.max_tower_approach_count.of_match = max(((intermediate.tower_approach_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_empty_ground_count.value = sum(intermediate.empty_ground_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_empty_ground_count.value, robot.max_empty_ground_count.of_match = max(((intermediate.empty_ground_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_hub_count.value = sum(intermediate.hub_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_hub_count.value, robot.max_hub_count.of_match = max(((intermediate.hub_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_push_home_count.value = sum(intermediate.push_home_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_push_home_count.value, robot.max_push_home_count.of_match = max(((intermediate.push_home_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_push_outpost_count.value = sum(intermediate.push_outpost_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_push_outpost_count.value, robot.max_push_outpost_count.of_match = max(((intermediate.push_outpost_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_block_count.value = sum(intermediate.block_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_block_count.value, robot.max_block_count.of_match = max(((intermediate.block_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_strike_opponent_count.value = sum(intermediate.strike_opponent_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_strike_opponent_count.value, robot.max_strike_opponent_count.of_match = max(((intermediate.strike_opponent_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            # robot.avg_normal_foul_count.value = sum(intermediate.normal_foul_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            # robot.max_normal_foul_count.value, robot.max_normal_foul_count.of_match = max(((intermediate.normal_foul_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            # robot.avg_tech_foul_count.value = sum(intermediate.tech_foul_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            # robot.max_tech_foul_count.value, robot.max_tech_foul_count.of_match = max(((intermediate.tech_foul_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_mid_dribble_count.value = sum(intermediate.mid_dribble_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values()) if len(robot_intermediates.values()) else 0
            robot.max_mid_dribble_count.value, robot.max_mid_dribble_count.of_match = max(((intermediate.mid_dribble_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
            robot.avg_front_dribble_count.value = sum(intermediate.front_dribble_count for intermediate in robot_intermediates.values()) / len(robot_intermediates.values())if len(robot_intermediates.values()) else 0
            robot.max_front_dribble_count.value, robot.max_front_dribble_count.of_match = max(((intermediate.front_dribble_count, match) for match, intermediate in robot_intermediates.items()), key=lambda x: x[0], default=(0, ''))
