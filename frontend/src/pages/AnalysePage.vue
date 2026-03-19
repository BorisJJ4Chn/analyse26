<script setup>
import { ref, onMounted } from 'vue'
import { request } from '../utils/request'


const robotIds = ref([])
const matchTypes = ref([])
const regions = ref([])
const selectedRobotIds = ref({})
const selectedMatchTypes = ref({})
const selectedRegion = ref('')
const results = ref([])
const loading = ref(false)
const quickGroups = ref([])
const currentGroupName = ref('')
const statSchema = ref([])
const rankingsCache = ref({})

// 加载可用数据
const loadAvailableData = async () => {
  request.get(`/api/available-data`).then((response) => {
    const data = response.data
    robotIds.value = data.robot_ids
    matchTypes.value = data.match_types
    regions.value = data.regions
    
    // 初始化选中状态字典
    const robotDict = {}
    data.robot_ids.forEach(id => {
      robotDict[id] = false
    })
    selectedRobotIds.value = robotDict
    
    const matchTypeDict = {}
    data.match_types.forEach(type => {
      matchTypeDict[type] = false
    })
    selectedMatchTypes.value = matchTypeDict
    
    // 初始化默认赛区
    if (data.regions.length > 0 && !selectedRegion.value) {
      selectedRegion.value = data.regions[0]
    }
  }).catch((error) => {
    console.error('加载可用数据失败:', error)
  })
};

// 加载指定赛区的可用队伍
const loadRobotsByRegion = async () => {
  if (!selectedRegion.value) return;
  
  request.get(`/api/available-data?region=${selectedRegion.value}`).then((response) => {
    const data = response.data
    robotIds.value = data.robot_ids
    
    // 重置选中状态字典
    const robotDict = {}
    data.robot_ids.forEach(id => {
      robotDict[id] = false
    })
    selectedRobotIds.value = robotDict
  }).catch((error) => {
    console.error('加载赛区队伍失败:', error)
  })
};

// 处理赛区选择变化
const handleRegionChange = () => {
  loadRobotsByRegion();
};

// 获取统计数据
const getData = async () => {
  // 检查是否有选中的队号和比赛类型
  const hasSelectedRobots = Object.values(selectedRobotIds.value).some(value => value)
  const hasSelectedMatchTypes = Object.values(selectedMatchTypes.value).some(value => value)
  
  if (!hasSelectedRobots || !hasSelectedMatchTypes) {
    return
  }
  
  // 提取选中的队号和比赛类型
  const selectedRobots = Object.keys(selectedRobotIds.value).filter(key => selectedRobotIds.value[key])
  const selectedMatches = Object.keys(selectedMatchTypes.value).filter(key => selectedMatchTypes.value[key])
  
  // 清除缓存
  rankingsCache.value = {}
  
  loading.value = true
  request.post(`/api/statistics`, {
    robot_ids: selectedRobots,
    match_types: selectedMatches,
    regions: [selectedRegion.value]
  }).then((response) => {
    const data = response.data
    results.value = data
  }).catch((error) => {
    console.error('获取统计数据失败:', error)
  }).finally(() => {
    loading.value = false
  })
}

// 提取所有统计项名称
const getStatNames = () => {
  if (statSchema.value.length > 0) {
    return statSchema.value.map(item => item.name);
  }
  
  if (results.value.length === 0) return [];
  
  const statNames = new Set();
  
  // 遍历第一个机器人的所有统计项
  const firstRobot = results.value[0];
  for (const key in firstRobot) {
    if (key !== '队号') {
      statNames.add(key);
    }
  }
  
  return Array.from(statNames);
};

// 获取统计项的默认排序方式
const getDefaultSort = (statName) => {
  if (statSchema.value.length > 0) {
    const item = statSchema.value.find(item => item.name === statName);
    return item ? item.default_sort === 'inc' : false;
  }
  return false; // 默认降序
}

// 计算排名
const calculateRankings = (statName, reverse = undefined) => {
  // 如果未指定排序方式，使用默认排序方式
  if (reverse === undefined) {
    reverse = getDefaultSort(statName);
  }
  
  // 生成缓存键
  const cacheKey = `${statName}_${reverse}`;
  
  // 检查缓存
  if (rankingsCache.value[cacheKey]) {
    return rankingsCache.value[cacheKey];
  }
  
  const values = results.value.map(robot => {
    const value = robot[statName];
    let keyValue = null
    if (typeof value === 'object' && value !== null) {
      if (value.type === 'valueItem') {
        if (Math.abs(value.value) < 1e-6) {
          if (reverse) {
            keyValue = Infinity
          } else {
            keyValue = 0
          }
        }
        else {
          keyValue = value.value
        }
      } else if (value.type === 'fracItem') {
        if (Math.abs(value.numerator) < 1e-6) {
          if (reverse) {
            keyValue = Infinity
          } else {
            keyValue = 0
          }
        }
        else if (Math.abs(value.denominator) < 1e-6) {
          if (reverse) {
            keyValue = Infinity
          } else {
            keyValue = 0
          }
        }
        else {
          keyValue = value.numerator / value.denominator;
        }
      }
    }
    return { id: robot['队号'], value: keyValue, of_match: value.of_match };
  });
  
  // 排序
  values.sort((a, b) => {
    return reverse ? a.value - b.value : b.value - a.value;
  });
  
  // 计算排名（支持并列）
  const rankings = {};
  let currentRank = 1;
  let previousValue = null;
  let sameValueCount = 0;
  
  values.forEach((item, index) => {
    if (item.value === Infinity) {
      rankings[item.id] = null;
      return;
    }
    
    if (Math.abs(item.value - previousValue) > 1e-6) {
      currentRank = index + 1 - sameValueCount;
      sameValueCount = 0;
    } else {
      sameValueCount++;
    }
    
    rankings[item.id] = currentRank;
    previousValue = item.value;
  });
  
  // 缓存结果
  rankingsCache.value[cacheKey] = rankings;
  
  return rankings;
};

// 计算group内子项的排名
const calculateGroupItemRankings = (statName, subKey, reverse = undefined) => {
  // 如果未指定排序方式，使用默认排序方式
  if (reverse === undefined) {
    reverse = getDefaultSort(statName);
  }
  
  // 生成缓存键
  const cacheKey = `${statName}_${subKey}_${reverse}`;
  
  // 检查缓存
  if (rankingsCache.value[cacheKey]) {
    return rankingsCache.value[cacheKey];
  }
  
  const values = results.value.map(robot => {
    const value = robot[statName];
    let keyValue = null
    if (typeof value === 'object' && value !== null) {
      const subValue = value[subKey];
      if (subValue) {
        if (subValue.type === 'valueItem') {
          // 升序排序：0值给予无穷大的key值；降序排序：0值正常处理
          if (subValue.value === 0) {
            if (reverse) {
              keyValue = Infinity
            } else {
              keyValue = 0
            }
          } else {
            keyValue = subValue.value
          }
        } else if (subValue.type === 'fracItem') {
          if (subValue.numerator === 0) {
            if (reverse) {
              keyValue = Infinity
            } else {
              keyValue = 0
            }
          } else if (subValue.denominator === 0) {
            if (reverse) {
              keyValue = Infinity
            } else {
              keyValue = 0
            }
          } else {
            keyValue = subValue.numerator;
          }
          if (statName === '手动低杆成功次数') {
            console.log(robot['队号'], keyValue, subValue)
          }
        }
      }
    }
    return { id: robot['队号'], value: keyValue, of_match: null };
  });
  
  // 排序
  values.sort((a, b) => {
    return reverse ? a.value - b.value : b.value - a.value;
  });
  
  // 计算排名（支持并列）
  const rankings = {};
  let currentRank = 1;
  let previousValue = null;
  let sameValueCount = 0;
  
  values.forEach((item, index) => {
    if (item.value === Infinity) {
      rankings[item.id] = null;
      return;
    }
    
    if (Math.abs(item.value - previousValue) > 1e-6) {
      currentRank = index + 1 - sameValueCount;
      sameValueCount = 0;
    } else {
      sameValueCount++;
    }
    
    rankings[item.id] = currentRank;
    previousValue = item.value;
  });
  
  // 缓存结果
  rankingsCache.value[cacheKey] = rankings;
  
  return rankings;
};

// 格式化统计值
const formatStatValue = (value) => {
  if (typeof value === 'object' && value !== null) {
    if (value.type === 'rangeItem') {
      // 检测无效值
      if (value.start > 1000000000000 && value.end < -1000000000000) {
        return { type: 'simple', value: '无' };
      }
      return { type: 'simple', value: `[${value.start}, ${value.end}]` };
    } else if (value.value !== undefined) {
      // 处理 percentage 类型
      if (value.type === 'percentage') {
        return { type: 'simple', value: `${value.value}%` };
      } else {
        return { type: 'simple', value: value.value };
      }
    } else if (value.numerator !== undefined) {
      return { type: 'simple', value: `${value.numerator}/${value.denominator}` };
    } else {
      // 处理 group 类型
      const groupItems = [];
      for (const [subKey, subValue] of Object.entries(value)) {
        // 处理 group 中的 percentage 类型
        let itemValue;
        if (subValue.value !== undefined) {
          itemValue = subValue.value;
        } else if (subValue.numerator !== undefined) {
          itemValue = `${subValue.numerator}/${subValue.denominator}`;
        }
        if (subValue.type === 'percentage') {
          itemValue = `${itemValue}%`;
        }
        groupItems.push({
          name: subKey,
          value: itemValue
        });
      }
      return { type: 'group', items: groupItems };
    }
  } else {
    return { type: 'simple', value: value };
  }
}

// 全选队伍
const selectAllRobots = () => {
  const newState = {}
  robotIds.value.forEach(id => {
    newState[id] = true
  })
  selectedRobotIds.value = newState
}

// 反选队伍
const deselectAllRobots = () => {
  const newState = {}
  robotIds.value.forEach(id => {
    newState[id] = false
  })
  selectedRobotIds.value = newState
}

// 加载快捷组
const loadQuickGroups = () => {
  const savedGroups = localStorage.getItem('frcQuickGroups')
  if (savedGroups) {
    quickGroups.value = JSON.parse(savedGroups)
  }
}

// 保存快捷组
const saveQuickGroup = () => {
  if (!currentGroupName.value.trim()) return
  
  const selectedRobots = Object.keys(selectedRobotIds.value).filter(key => selectedRobotIds.value[key])
  const newGroup = {
    name: currentGroupName.value.trim(),
    robots: selectedRobots
  }
  
  quickGroups.value.push(newGroup)
  localStorage.setItem('frcQuickGroups', JSON.stringify(quickGroups.value))
  currentGroupName.value = ''
}

// 加载快捷组
const loadQuickGroup = (group) => {
  const newState = {}
  robotIds.value.forEach(id => {
    // 确保类型匹配，将id转换为字符串进行比较
    newState[id] = group.robots.includes(id.toString())
  })
  selectedRobotIds.value = newState
}

// 删除快捷组
const deleteQuickGroup = (index) => {
  quickGroups.value.splice(index, 1)
  localStorage.setItem('frcQuickGroups', JSON.stringify(quickGroups.value))
}

// 加载统计项schema
const loadStatSchema = async () => {
  request.get(`/api/stat-schema`).then((response) => {
    statSchema.value = response.data
  }).catch((error) => {
    console.error('加载统计项schema失败:', error)
  })
}

// 页面加载时获取可用数据
onMounted(() => {
  loadAvailableData()
  loadStatSchema()
  loadQuickGroups()
})

</script>

<template>
  <div class="analyse-page">
    <h1>FRC 数据分析</h1>
    
    <div class="main-container">
      <div class="left-section">
        <!-- 筛选条件区域 -->
        <div class="filter-section">
          <h2>筛选条件</h2>
          
          <div class="filter-content">
            <div class="filter-left">
              <div class="filter-group">
                <div class="filter-header">
                  <h3>队号</h3>
                  <div class="filter-actions">
                    <button class="action-btn" @click="selectAllRobots">全选</button>
                    <button class="action-btn" @click="deselectAllRobots">反选</button>
                  </div>
                </div>
                <div v-if="robotIds.length > 0">
                  <div class="custom-select-container">
                    <div class="custom-select-options">
                      <div 
                        v-for="id in robotIds" 
                        :key="id"
                        class="custom-select-option"
                        :class="{ selected: selectedRobotIds[id] }"
                      >
                        <input 
                          type="checkbox" 
                          :id="`robot-${id}`" 
                          v-model="selectedRobotIds[id]"
                          @click.stop
                        >
                        <label :for="`robot-${id}`">{{ id }}</label>
                      </div>
                    </div>
                  </div>
                </div>
                <div v-else class="loading">加载中队号...</div>
              </div>
            </div>
            
            <div class="filter-right">
              <div class="filter-group">
                <h3>赛区</h3>
                <div v-if="regions.length > 0">
                  <div class="custom-select-container">
                    <div class="custom-select-options">
                      <div 
                        v-for="region in regions" 
                        :key="region"
                        class="custom-select-option"
                        :class="{ selected: selectedRegion === region }"
                        @click="selectedRegion = region; handleRegionChange()"
                      >
                        <input 
                          type="radio" 
                          :id="`region-${region}`" 
                          :value="region"
                          v-model="selectedRegion"
                          @click.stop
                        >
                        <label :for="`region-${region}`">{{ region }}</label>
                      </div>
                    </div>
                  </div>
                </div>
                <div v-else class="loading">加载中赛区...</div>
              </div>
              
              <div class="filter-group">
                <h3>比赛类型</h3>
                <div v-if="matchTypes.length > 0">
                  <div class="custom-select-container">
                    <div class="custom-select-options">
                      <div 
                        v-for="type in matchTypes" 
                        :key="type"
                        class="custom-select-option"
                        :class="{ selected: selectedMatchTypes[type] }"
                      >
                        <input 
                          type="checkbox" 
                          :id="`match-${type}`" 
                          v-model="selectedMatchTypes[type]"
                          @click.stop
                        >
                        <label :for="`match-${type}`">{{ type }}</label>
                      </div>
                    </div>
                  </div>
                </div>
                <div v-else class="loading">加载中比赛类型...</div>
              </div>
            </div>
          </div>
          
          <button 
            class="get-data-btn" 
            @click="getData" 
            :disabled="loading || selectedRobotIds.length === 0 || selectedMatchTypes.length === 0"
          >
            {{ loading ? '获取中...' : '获取统计数据' }}
          </button>
        </div>
        
        <!-- 快捷组区域 -->
        <div class="quick-group-section">
          <h2>快捷组</h2>
          <div class="quick-group-content">
            <div class="save-group">
              <input 
                type="text" 
                v-model="currentGroupName" 
                placeholder="输入快捷组名称" 
                class="group-name-input"
              >
              <button class="save-group-btn" @click="saveQuickGroup" :disabled="!currentGroupName.trim()">
                保存当前选择
              </button>
            </div>
            <div class="group-list">
              <div v-if="quickGroups.length === 0" class="no-groups">
                暂无快捷组
              </div>
              <div v-else class="group-item" v-for="(group, index) in quickGroups" :key="index">
                <div class="group-info">
                  <span class="group-name">{{ group.name }}</span>
                  <span class="group-count">{{ group.robots.length }} 个队伍</span>
                  <button class="load-group-btn" @click="loadQuickGroup(group)">加载</button>
                  <button class="delete-group-btn" @click="deleteQuickGroup(index)">删除</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <div class="right-section">
        <div class="results-section">
          <h2>统计结果</h2>
          <div v-if="loading" class="loading">正在计算统计数据...</div>
          <div v-else-if="results.length === 0" class="no-data">请选择筛选条件并点击获取数据</div>
          <div v-else>
            <div class="table-container">
              <table class="stats-table">
                <thead>
                  <tr>
                    <th>统计项</th>
                    <th v-for="robot in results" :key="robot['队号']">{{ robot['队号'] }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="statName in getStatNames()" :key="statName">
                    <td class="stat-name">
                      <span>{{ statName }}</span>
                    </td>
                    <td v-for="robot in results" :key="robot['队号']">
                      <template v-if="formatStatValue(robot[statName]).type === 'simple'">
                        <div class="stat-value">{{ formatStatValue(robot[statName]).value }}</div>
                        <div class="stat-rank">排名: {{ calculateRankings(statName)[robot['队号']] }}</div>
                        <div v-if="robot[statName] && robot[statName].of_match" class="stat-of-match">场次: {{ robot[statName].of_match }}</div>
                      </template>
                      <template v-else-if="formatStatValue(robot[statName]).type === 'group'">
                        <div class="group-item" v-for="(item, index) in formatStatValue(robot[statName]).items" :key="index">
                          <div class="group-item-name">{{ item.name }}</div>
                          <div class="group-item-value">{{ item.value }}</div>
                          <div class="group-item-rank">排名: {{ calculateGroupItemRankings(statName, item.name)[robot['队号']] }}</div>
                          <div v-if="robot[statName] && robot[statName][item.name] && robot[statName][item.name].of_match" class="group-item-of-match">场次: {{ robot[statName][item.name].of_match }}</div>
                        </div>
                      </template>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.analyse-page {
  width: 100vw;
  height: 100vh;
  margin: 0;
  padding: 0;
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  background-color: #f0f2f5;
  color: #333;
  box-sizing: border-box;
  overflow: hidden;
}

h1 {
  text-align: center;
  color: #2c3e50;
  font-size: 28px;
  font-weight: 600;
  height: 3vh;
}

.main-container {
  display: flex;
  gap: 20px;
  height: 97vh;
  padding: 20px;
  box-sizing: border-box;
  overflow: hidden;
}

.left-section {
  flex: 0 0 30%;
  display: flex;
  flex-direction: column;
  gap: 20px;
  overflow: hidden;
}

.right-section {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.filter-section {
  background-color: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  border: 1px solid #eaeaea;
  flex: 0 0 auto;
}

.filter-content {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
}

.filter-left {
  flex: 1;
}

.filter-right {
  flex: 1;
}

.quick-group-section {
  background-color: white;
  padding: 12px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  border: 1px solid #eaeaea;
  flex: 0 0 auto;
  max-height: 220px;
  display: flex;
  flex-direction: column;
}

.quick-group-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.group-list {
  flex: 1;
  overflow-y: auto;
  border: 1px solid #eaeaea;
  border-radius: 8px;
  padding: 6px;
  min-height: 0;
  max-height: 140px;
}

.save-group {
  margin-bottom: 12px;
  display: flex;
  gap: 8px;
}

.group-name-input {
  flex: 1;
  padding: 10px 16px;
  border: 1px solid #ced4da;
  border-radius: 8px;
  font-size: 14px;
  transition: all 0.2s ease;
}

.group-name-input:focus {
  outline: none;
  border-color: #4CAF50;
  box-shadow: 0 0 0 3px rgba(76, 175, 80, 0.1);
}

.save-group-btn {
  padding: 8px 16px;
  background-color: #4CAF50;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 500;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.save-group-btn:hover:not(:disabled) {
  background-color: #45a049;
}

.save-group-btn:disabled {
  background-color: #cccccc;
  cursor: not-allowed;
}

.group-list {
  flex: 1;
  overflow-y: auto;
  border: 1px solid #eaeaea;
  border-radius: 8px;
  padding: 12px;
}

.no-groups {
  text-align: center;
  padding: 40px;
  color: #6c757d;
  font-style: italic;
}

.group-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 8px;
  border-bottom: 1px solid #eaeaea;
  transition: all 0.2s ease;
  min-height: 32px;
  height: auto;
  flex-wrap: nowrap;
}

.group-item:last-child {
  border-bottom: none;
}

.group-item:hover {
  background-color: #f8f9fa;
  border-radius: 6px;
}

.group-info {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.group-name {
  font-weight: 600;
  color: #2c3e50;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.group-count {
  font-size: 11px;
  color: #6c757d;
  white-space: nowrap;
}

.group-actions {
  display: flex;
  gap: 4px;
  align-items: center;
}

.load-group-btn {
  padding: 4px 8px;
  background-color: #3498db;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 11px;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.load-group-btn:hover {
  background-color: #2980b9;
}

.delete-group-btn {
  padding: 4px 8px;
  background-color: #e74c3c;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 11px;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.delete-group-btn:hover {
  background-color: #c0392b;
}

.filter-section h2 {
  margin-bottom: 24px;
  color: #2c3e50;
  font-size: 20px;
  font-weight: 600;
  border-bottom: 2px solid #4CAF50;
  padding-bottom: 10px;
}

.filter-group {
  margin-bottom: 24px;
}

.filter-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.filter-header h3 {
  margin: 0;
  color: #34495e;
  font-size: 16px;
  font-weight: 500;
}

.filter-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  padding: 6px 12px;
  background-color: #f8f9fa;
  color: #495057;
  border: 1px solid #ced4da;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.2s ease;
}

.action-btn:hover {
  background-color: #e9ecef;
  border-color: #adb5bd;
}

.checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}

.checkbox-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  background-color: #f8f9fa;
  transition: all 0.2s ease;
}

.checkbox-item:hover {
  background-color: #e9ecef;
}

.checkbox-item input[type="checkbox"] {
  accent-color: #4CAF50;
  width: 16px;
  height: 16px;
}

.checkbox-item label {
  color: #495057;
  font-size: 14px;
  cursor: pointer;
  margin: 0;
}

.custom-select-container {
  width: 100%;
  border: 1px solid #ced4da;
  border-radius: 8px;
  background-color: white;
  max-height: 200px;
  overflow-y: auto;
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.1);
}

.custom-select-options {
  padding: 4px 0;
}

.custom-select-option {
  display: flex;
  align-items: center;
  padding: 8px 16px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.custom-select-option:hover {
  background-color: #f8f9fa;
}

.custom-select-option.selected {
  background-color: #e8f5e9;
  border-left: 4px solid #4CAF50;
}

.custom-select-option input[type="checkbox"] {
  accent-color: #4CAF50;
  width: 16px;
  height: 16px;
  margin-right: 10px;
  cursor: pointer;
}

.custom-select-option label {
  color: #495057;
  font-size: 14px;
  cursor: pointer;
  margin: 0;
  flex: 1;
}

.select-hint {
  margin-top: 6px;
  font-size: 12px;
  color: #6c757d;
  font-style: italic;
}

.get-data-btn {
  background-color: #4CAF50;
  color: white;
  padding: 12px 24px;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 16px;
  font-weight: 500;
  transition: all 0.3s ease;
  box-shadow: 0 2px 4px rgba(76, 175, 80, 0.3);
}

.get-data-btn:hover:not(:disabled) {
  background-color: #45a049;
  box-shadow: 0 4px 8px rgba(76, 175, 80, 0.4);
  transform: translateY(-1px);
}

.get-data-btn:disabled {
  background-color: #cccccc;
  cursor: not-allowed;
  box-shadow: none;
  transform: none;
}

.results-section {
  background-color: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  border: 1px solid #eaeaea;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.results-section h2 {
  margin-bottom: 24px;
  color: #2c3e50;
  font-size: 20px;
  font-weight: 600;
  border-bottom: 2px solid #4CAF50;
  padding-bottom: 10px;
}

.loading {
  text-align: center;
  padding: 40px;
  font-size: 18px;
  color: #6c757d;
  background-color: #f8f9fa;
  border-radius: 8px;
  margin: 20px 0;
}

.no-data {
  text-align: center;
  padding: 40px;
  font-size: 16px;
  color: #6c757d;
  background-color: #f8f9fa;
  border-radius: 8px;
  margin: 20px 0;
}

.robot-list {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.robot-card {
  border: 1px solid #eaeaea;
  border-radius: 12px;
  padding: 24px;
  background-color: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  transition: all 0.3s ease;
}

.robot-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  transform: translateY(-2px);
}

.robot-header {
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid #eaeaea;
}

.robot-header h3 {
  margin: 0;
  color: #2c3e50;
  font-size: 20px;
  font-weight: 600;
}

.robot-details {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 20px;
}

.detail-item {
  padding: 12px;
  border-radius: 8px;
  background-color: #f8f9fa;
  transition: all 0.2s ease;
}

.detail-item:hover {
  background-color: #e9ecef;
}

.detail-label {
  font-weight: 600;
  color: #495057;
  margin-right: 10px;
  display: block;
  margin-bottom: 4px;
  font-size: 14px;
}

.detail-value {
  color: #2c3e50;
  font-size: 14px;
  line-height: 1.4;
}

.sub-detail {
  margin-left: 20px;
  margin-top: 8px;
  font-size: 13px;
  color: #6c757d;
  padding: 4px 0;
}

.table-container {
  overflow-x: auto;
  overflow-y: auto;
  margin: 20px 0;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  flex: 1;
  min-height: 0;
  max-height: 76vh;
}

.stats-table {
  width: auto;
  border-collapse: collapse;
  background-color: white;
  table-layout: auto;
}

.stats-table th,
.stats-table td {
  padding: 12px 16px;
  text-align: center;
  border-bottom: 1px solid #eaeaea;
}

.stats-table th {
  background-color: #f8f9fa;
  font-weight: 600;
  color: #2c3e50;
  position: sticky;
  top: 0;
  z-index: 1;
  white-space: nowrap;
}

.stats-table th:first-child,
.stats-table td:first-child {
  font-weight: 600;
  background-color: #f8f9fa;
  position: sticky;
  left: 0;
  z-index: 2;
  border-right: 1px solid #eaeaea;
  text-align: center;
  white-space: nowrap;
  min-width: 150px;
}

.stats-table tr:hover {
  background-color: #f8f9fa;
}

.stats-table tr:hover td:first-child {
  background-color: #e8f5e9;
}

.group-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
  padding: 8px;
  background-color: #f0f8f0;
  border-radius: 4px;
}

.group-item:last-child {
  margin-bottom: 0;
}

.group-item-name {
  font-size: 12px;
  font-weight: 600;
  color: #6c757d;
  text-align: center;
}

.group-item-value {
  font-size: 14px;
  color: #2c3e50;
  text-align: center;
}

.stat-value {
  font-size: 14px;
  color: #2c3e50;
  text-align: center;
  margin-bottom: 4px;
}

.stat-rank {
  font-size: 12px;
  color: #6c757d;
  text-align: center;
  font-weight: 500;
}

.stat-of-match {
  font-size: 11px;
  color: #95a5a6;
  text-align: center;
  margin-top: 2px;
}

.group-item-rank {
  font-size: 11px;
  color: #6c757d;
  text-align: center;
  font-weight: 500;
  margin-top: 2px;
}

.group-item-of-match {
  font-size: 10px;
  color: #95a5a6;
  text-align: center;
  margin-top: 2px;
}

@media (max-width: 768px) {
  .analyse-page {
    padding: 15px;
  }
  
  .filter-section,
  .results-section {
    padding: 20px;
  }
  
  .robot-details {
    grid-template-columns: 1fr;
    gap: 16px;
  }
  
  .checkbox-group {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .checkbox-item {
    width: 100%;
    padding: 8px 16px;
  }
  
  h1 {
    font-size: 24px;
  }
  
  h2 {
    font-size: 18px;
  }
}
</style>
