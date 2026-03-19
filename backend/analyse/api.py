from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
from analyse import Analyst
from robot import Robot

app = Flask(__name__)
CORS(app)  # 添加 CORS 支持

# 固定的 users 列表
FIXED_USERS = {
    'Northern Lights': [
        "huangzechun",
        "jiyongxin",
        "liangyuyao",
        "luyuncheng",
        "shiyuxuan",
        "yaoruixin",
        "zhangzimo",
        "songyuda",
        "gongguoer",
        "maobingze"
    ],
    'Shanghai': [
        'gengruiyang',
        'caojuntao',
        'gejiayin',
        'maobingze',
        'quzekai',
        'yaoruixin', 
        'yujiahan',
        'weiziyuan',
        'lvzhouxuan'
    ]
}
MATCH_TYPES = [
    "Qualification",
    "Practice"
]
REGIONS = [
    "Northern Lights",
    "Shanghai"
]


# 收集所有可用的队号和比赛类型
def collect_available_data(region=None):
    """
    从数据文件中收集所有可用的队号和比赛类型
    """
    data_path = os.path.abspath("data/raw")
    robot_ids = set()

    if not region:
        return []

    # 遍历所有用户目录
    for owner in os.listdir(data_path):
        if owner in FIXED_USERS[region]:
            for file in os.listdir(f"{data_path}/{owner}"):
                if file.endswith(".json"):
                    # 提取队号和地区
                    try:
                        # 文件名格式: 队号_地区_比赛类型_时间.json
                        parts = file.split("_")
                        if parts:
                            robot_id = int(parts[0])
                            # 检查地区是否匹配
                            if region:
                                # 地区名称可能包含下划线，需要重新组合
                                region_parts = []
                                i = 1
                                while i < len(parts) and not parts[i].startswith("Q") and not parts[i].startswith("P"):
                                    region_parts.append(parts[i])
                                    i += 1
                                file_region = "_".join(region_parts)
                                if file_region == region:
                                    robot_ids.add(robot_id)
                            else:
                                robot_ids.add(robot_id)
                    except:
                        pass
    return sorted(robot_ids)

@app.route('/api/available-data', methods=['GET'])
def get_available_data():
    """
    获取所有可用的队号和比赛类型
    """
    region = request.args.get('region')
    robot_ids = collect_available_data(region)
    return jsonify({
        'robot_ids': robot_ids,
        'match_types': MATCH_TYPES,
        'regions': REGIONS
    }), 200

@app.route('/api/statistics', methods=['POST'])
def get_statistics():
    """
    根据前端选择的参数获取统计数据
    """
    data = request.get_json()
    
    # 提取参数
    robot_ids = data.get('robot_ids', [])
    match_types = data.get('match_types', [])
    regions = data.get('regions', [])

    if not robot_ids or not regions or not match_types:
        return jsonify({'error': '请选择队号、地区和比赛类型'}), 400
    
    # 创建 Analyst 对象
    conditions = {
        'robot_ids': list(map(int, robot_ids)),
        'users': sum((FIXED_USERS[region] for region in regions), []),
        'regions': regions,
        'match_types': match_types
    }

    print(conditions)
    
    analyst = Analyst(conditions)
    analyst.run()
    
    # 收集所有 robot 的 __str__ 结果
    results = []
    for robot in analyst.robots.values():
        robot_data = json.loads(robot.__str__())
        results.append(robot_data)
    
    with open("statistics.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)
    return jsonify(results)

@app.route('/api/stat-schema', methods=['GET'])
def get_stat_schema():
    """
    获取统计项的schema
    """
    schema = Robot.get_schema()
    return jsonify(schema), 200

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=3001)
