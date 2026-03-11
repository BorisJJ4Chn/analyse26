import csv
from typing import Dict, List, Any
from robot import Robot, valueItem, fracItem, percentageItem, rangeItem, valueItemGroup, fracItemGroup, percentageItemGroup

class CSVExporter:
    @staticmethod
    def export(analyst, output_path: str):
        """
        将 Analyst 的数据导出为 CSV 格式
        :param analyst: Analyst 对象
        :param output_path: 输出 CSV 文件路径
        """
        # 收集所有列名
        columns = ['队号']
        column_map = {}
        
        # 先收集所有可能的列名
        for robot in analyst.robots.values():
            for attr_name, attr_value in robot.__dict__.items():
                if attr_name == 'team_number':
                    continue
                
                if isinstance(attr_value, (valueItem, fracItem, percentageItem, rangeItem)):
                    if attr_value.name not in column_map:
                        columns.append(attr_value.name)
                        column_map[attr_value.name] = attr_value.__class__
                elif isinstance(attr_value, (valueItemGroup, fracItemGroup, percentageItemGroup)):
                    for item in attr_value.items:
                        if not f"{item.name}({attr_value.name})" in column_map:
                            columns.append(f"{item.name}({attr_value.name})")
                            column_map[f"{item.name}({attr_value.name})"] = item.__class__
        
        # 写入 CSV 文件
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            
            # 写入每一行数据
            for robot in analyst.robots.values():
                row = [robot.team_number]
                
                for column_name in columns[1:]:  # 跳过队号列
                    # 查找对应的值
                    value = CSVExporter._get_value(robot, column_name)
                    row.append(value)
                
                writer.writerow(row)
    
    @staticmethod
    def _get_value(robot: Robot, column_name: str) -> str:
        """
        获取机器人对应列的值
        :param robot: Robot 对象
        :param column_name: 列名
        :return: 格式化后的值
        """
        for attr_name, attr_value in robot.__dict__.items():
            if attr_name == 'team_number':
                continue
            
            if isinstance(attr_value, (valueItem, fracItem, percentageItem, rangeItem)):
                if attr_value.name == column_name:
                    return CSVExporter._format_item(attr_value)
            elif isinstance(attr_value, (valueItemGroup, fracItemGroup, percentageItemGroup)):
                for item in attr_value.items:
                    if f"{item.name}({attr_value.name})" == column_name:
                        return CSVExporter._format_item(item)
        
        return ''  # 如果找不到对应的值，返回空字符串
    
    @staticmethod
    def _format_item(item: Any) -> str:
        """
        格式化统计项为字符串
        :param item: 统计项
        :return: 格式化后的字符串
        """
        if isinstance(item, rangeItem):
            return f"[{item.start:.2f}, {item.end:.2f}]"
        elif isinstance(item, valueItem):
            return f"{item.value:.2f}"
        elif isinstance(item, fracItem):
            return f"{item.numerator:.2f}/{item.denominator:.2f}"
        elif isinstance(item, percentageItem):
            return f"{item.value * 100:.2f}%"
        else:
            return str(item)
