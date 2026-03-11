class RobotPre:
    def __init__(self):
        self.processed: list[dict] = []
    
    def process(self, actions):
        _start: int = 0
        actions.sort(key=lambda x: x["timestamp"])
        for action in actions:
            if action["type"] == 'give_up':
                _start = action["timestamp"]
            elif action["type"] == 'climb_start':
                _start = action["timestamp"]
            elif action["type"] == 'climb_end':
                self.processed.append({
                    'type': 'climb',
                    'last_timestamp': _start,
                    'timestamp': action["timestamp"],
                    'success': action.get("success", False),
                    'position': action.get("position", "mid"),
                    'height': action.get("height", "low"),
                })
                _start = action["timestamp"]
            elif action["type"] == 'release_ball':
                self.processed.append({
                    'type': 'release_ball',
                    'last_timestamp': _start,
                    'timestamp': action["timestamp"],
                    'position': action.get("position", 'other'),
                    'moving': action.get("moving", False),
                    'defended': action.get("defended", False),
                })
                _start = action["timestamp"]
            else:
                self.processed.append(action)
