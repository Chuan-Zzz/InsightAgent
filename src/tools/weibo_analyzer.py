# -*- coding: utf-8 -*-
"""
微博数据分析工具 - 整合 weibo-data-analyzer-skill 功能
支持数据分析、可视化图表和 HTML 报告生成
"""
import os
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import Counter

import pandas as pd
import numpy as np


COLUMN_MAP = {
    'id': 'id',
    'bid': 'bid',
    'user_id': 'user_id',
    'screen_name': '用户昵称',
    'text': '微博正文',
    'article_url': '头条文章 url',
    'location': '发布位置',
    'at_users': '艾特用户',
    'topics': '话题',
    'reposts_count': '转发数',
    'comments_count': '评论数',
    'attitudes_count': '点赞数',
    'created_at': '发布时间',
    'source': '发布工具',
    'pics': '微博图片 url',
    'video_url': '微博视频 url',
    'retweet_id': 'retweet_id',
    'ip': 'ip',
    'user_authentication': 'user_authentication',
    'vip_type': '会员类型',
    'vip_level': '会员等级',
}


def load_csv(file_path: str) -> pd.DataFrame:
    """加载 CSV 文件，自动检测编码"""
    encodings = ['utf-8', 'gbk', 'gb2312', 'utf-8-sig', 'latin1']
    for encoding in encodings:
        try:
            df = pd.read_csv(file_path, encoding=encoding)
            return df
        except Exception:
            continue
    raise Exception("无法读取 CSV 文件，请检查文件编码")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """将英文列名映射为中文列名"""
    rename_map = {}
    for col in df.columns:
        col_lower = col.lower().strip()
        if col_lower in COLUMN_MAP:
            chinese_name = COLUMN_MAP[col_lower]
            if chinese_name != col:
                rename_map[col] = chinese_name

    if rename_map:
        df = df.rename(columns=rename_map)

    required_cols = ['用户昵称', '微博正文', '转发数', '评论数', '点赞数', '发布时间',
                     'ip', '发布位置', '艾特用户', '话题', '发布工具',
                     '微博图片 url', '微博视频 url', 'user_authentication', '会员类型', '会员等级']

    for col in required_cols:
        if col not in df.columns:
            if col == '用户昵称':
                df[col] = '未知用户'
            elif col in ['转发数', '评论数', '点赞数']:
                df[col] = 0
            elif col == '发布时间':
                df[col] = pd.NaT
            else:
                df[col] = None

    return df


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """数据清洗"""
    numeric_cols = ['转发数', '评论数', '点赞数']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        else:
            df[col] = 0

    if '发布时间' in df.columns:
        df['发布时间'] = pd.to_datetime(df['发布时间'], errors='coerce')
        df['发布小时'] = df['发布时间'].dt.hour
        df['发布星期'] = df['发布时间'].dt.dayofweek
        df['发布日期'] = df['发布时间'].dt.date

    df['总互动数'] = df['转发数'] + df['评论数'] + df['点赞数']

    return df


def basic_statistics(df: pd.DataFrame) -> Dict[str, Any]:
    """基础统计分析"""
    stats = {
        '总微博数': len(df),
        '总转发数': int(df['转发数'].sum()),
        '总评论数': int(df['评论数'].sum()),
        '总点赞数': int(df['点赞数'].sum()),
        '总互动数': int(df['总互动数'].sum()),
        '平均转发数': round(df['转发数'].mean(), 2),
        '平均评论数': round(df['评论数'].mean(), 2),
        '平均点赞数': round(df['点赞数'].mean(), 2),
        '平均互动数': round(df['总互动数'].mean(), 2),
        '中位互动数': round(df['总互动数'].median(), 2),
        '最大互动数': int(df['总互动数'].max()),
        '最小互动数': int(df['总互动数'].min()),
    }

    if '发布时间' in df.columns:
        valid_dates = df['发布时间'].dropna()
        if len(valid_dates) > 0:
            stats['最早发布时间'] = str(valid_dates.min())
            stats['最晚发布时间'] = str(valid_dates.max())

    return stats


def interaction_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """互动数据分析"""
    analysis = {}

    analysis['互动分布'] = {
        '转发数_标准差': round(df['转发数'].std(), 2),
        '评论数_标准差': round(df['评论数'].std(), 2),
        '点赞数_标准差': round(df['点赞数'].std(), 2),
    }

    top10 = df.nlargest(10, '总互动数')[['用户昵称', '微博正文', '转发数', '评论数', '点赞数', '总互动数', '发布时间']]
    analysis['top10_微博'] = top10.to_dict('records')

    total = df[['转发数', '评论数', '点赞数']].sum()
    total_sum = total.sum()
    if total_sum > 0:
        analysis['互动构成'] = {
            '转发占比': round(total['转发数'] / total_sum * 100, 2),
            '评论占比': round(total['评论数'] / total_sum * 100, 2),
            '点赞占比': round(total['点赞数'] / total_sum * 100, 2),
        }

    return analysis


def time_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """时间分析"""
    analysis = {}

    if '发布时间' not in df.columns:
        return analysis

    daily = df.groupby('发布日期').agg({
        '微博正文': 'count',
        '总互动数': 'sum'
    }).rename(columns={'微博正文': '发布数量', '总互动数': '总互动数'})

    analysis['按日统计'] = {}
    for date, row in daily.iterrows():
        date_str = str(date)
        analysis['按日统计'][date_str] = {
            '发布数量': int(row['发布数量']),
            '总互动数': int(row['总互动数'])
        }

    if '发布小时' in df.columns:
        hourly = df.groupby('发布小时').size()
        analysis['按小时分布'] = {int(k): int(v) for k, v in hourly.items()}

    if '发布星期' in df.columns:
        weekday_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        weekly = df.groupby('发布星期').agg({
            '微博正文': 'count',
            '总互动数': 'mean'
        })
        analysis['按星期统计'] = {weekday_map.get(k, str(k)): {'发布数量': int(v['微博正文']), '平均互动数': round(v['总互动数'], 2)} for k, v in weekly.iterrows()}

    return analysis


def geography_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """地域分析"""
    analysis = {}

    if 'ip' in df.columns and df['ip'].notna().any():
        ip_dist = df['ip'].value_counts().head(20)
        analysis['IP 属地分布'] = {str(k): int(v) for k, v in ip_dist.items()}

    if '发布位置' in df.columns and df['发布位置'].notna().any():
        location_dist = df['发布位置'].value_counts().head(20)
        analysis['发布位置分布'] = {str(k): int(v) for k, v in location_dist.items()}

    return analysis


def user_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """用户画像分析"""
    analysis = {}

    if 'user_authentication' in df.columns and df['user_authentication'].notna().any():
        auth_dist = df['user_authentication'].value_counts()
        analysis['认证类型分布'] = {str(k): int(v) for k, v in auth_dist.items()}

        auth_interaction = df.groupby('user_authentication')['总互动数'].mean()
        analysis['认证类型互动表现'] = {str(k): round(v, 2) for k, v in auth_interaction.items()}

    if '会员类型' in df.columns and df['会员类型'].notna().any():
        member_dist = df['会员类型'].value_counts()
        analysis['会员类型分布'] = {str(k): int(v) for k, v in member_dist.items()}

    if '会员等级' in df.columns and df['会员等级'].notna().any():
        level_dist = df['会员等级'].value_counts().head(10)
        analysis['会员等级分布'] = {str(k): int(v) for k, v in level_dist.items()}

    return analysis


def content_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """内容分析"""
    analysis = {}

    if '话题' in df.columns:
        topics = []
        for topic_list in df['话题'].dropna():
            if isinstance(topic_list, str):
                for t in topic_list.split(','):
                    if t.strip():
                        topics.append(t.strip())
        if topics:
            topic_counts = pd.Series(topics).value_counts().head(20)
            analysis['热门话题'] = {str(k): int(v) for k, v in topic_counts.items()}

    if '艾特用户' in df.columns:
        mentions = []
        for mention_list in df['艾特用户'].dropna():
            if isinstance(mention_list, str):
                for m in mention_list.split(','):
                    if m.strip():
                        mentions.append(m.strip())
        if mentions:
            mention_counts = pd.Series(mentions).value_counts().head(20)
            analysis['热门@用户'] = {str(k): int(v) for k, v in mention_counts.items()}

    if '发布工具' in df.columns and df['发布工具'].notna().any():
        tool_dist = df['发布工具'].value_counts()
        analysis['发布工具分布'] = {str(k): int(v) for k, v in tool_dist.items()}

    has_image = df['微博图片 url'].notna() & (df['微博图片 url'] != '')
    has_video = df['微博视频 url'].notna() & (df['微博视频 url'] != '')

    analysis['媒体内容统计'] = {
        '带图微博数': int(has_image.sum()),
        '带视频微博数': int(has_video.sum()),
        '纯文本微博数': int((~has_image & ~has_video).sum()),
    }

    analysis['媒体互动表现'] = {
        '带图平均互动': round(df[has_image]['总互动数'].mean(), 2) if has_image.any() else 0,
        '带视频平均互动': round(df[has_video]['总互动数'].mean(), 2) if has_video.any() else 0,
        '纯文本平均互动': round(df[~has_image & ~has_video]['总互动数'].mean(), 2),
    }

    return analysis


def generate_markdown_report(stats: Dict, interaction: Dict, time_a: Dict, geo_a: Dict, user_a: Dict, content_a: Dict, keyword: str = "") -> str:
    """生成 Markdown 报告"""
    report = []
    report.append("# 微博数据分析报告")
    report.append(f"\n**关键词**：{keyword or '未知'}")
    report.append(f"\n**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("\n---\n")

    report.append("## 一、基础统计\n")
    for k, v in stats.items():
        report.append(f"- **{k}**: {v}")
    report.append("\n")

    report.append("## 二、互动数据分析\n")
    report.append("### 互动构成\n")
    if '互动构成' in interaction:
        for k, v in interaction['互动构成'].items():
            report.append(f"- {k}: {v}%")
    report.append("\n")

    report.append("### Top 10 热门微博\n")
    if 'top10_微博' in interaction:
        for i, wb in enumerate(interaction['top10_微博'], 1):
            content = str(wb.get('微博正文', ''))[:50] + "..." if len(str(wb.get('微博正文', ''))) > 50 else wb.get('微博正文', '')
            report.append(f"{i}. **{wb.get('用户昵称', '未知')}**: {content}")
            report.append(f"   - 转发:{wb.get('转发数', 0)} 评论:{wb.get('评论数', 0)} 点赞:{wb.get('点赞数', 0)} 总互动:{wb.get('总互动数', 0)}\n")

    report.append("## 三、时间分析\n")
    if '按星期统计' in time_a:
        report.append("### 按星期统计\n")
        for day, data in time_a['按星期统计'].items():
            report.append(f"- {day}: 发布{data['发布数量']}条，平均互动{data['平均互动数']}")
    report.append("\n")

    if '按小时分布' in time_a:
        report.append("### 按小时分布\n")
        hours = sorted(time_a['按小时分布'].keys())
        for h in hours:
            report.append(f"- {h}点: {time_a['按小时分布'][h]}条")
    report.append("\n")

    report.append("## 四、地域分析\n")
    if 'IP 属地分布' in geo_a:
        report.append("### IP 属地 Top10\n")
        for i, (ip, count) in enumerate(list(geo_a['IP 属地分布'].items())[:10], 1):
            report.append(f"{i}. {ip}: {count}条")
    report.append("\n")

    report.append("## 五、用户画像分析\n")
    if '认证类型分布' in user_a:
        report.append("### 认证类型分布\n")
        for auth, count in user_a['认证类型分布'].items():
            report.append(f"- {auth}: {count}人")
    report.append("\n")

    report.append("## 六、内容分析\n")
    if '媒体内容统计' in content_a:
        report.append("### 媒体内容统计\n")
        for k, v in content_a['媒体内容统计'].items():
            report.append(f"- {k}: {v}")
    report.append("\n")

    if '热门话题' in content_a:
        report.append("### 热门话题 Top10\n")
        for i, (topic, count) in enumerate(list(content_a['热门话题'].items())[:10], 1):
            report.append(f"{i}. {topic}: {count}次")
    report.append("\n")

    if '发布工具分布' in content_a:
        report.append("### 发布工具 Top5\n")
        for i, (tool, count) in enumerate(list(content_a['发布工具分布'].items())[:5], 1):
            report.append(f"{i}. {tool}: {count}次")

    return "\n".join(report)


HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>微博数据分析报告</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/echarts@4.9.0/map/js/china.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/echarts-wordcloud@2.1.0/dist/echarts-wordcloud.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .header {
            text-align: center;
            color: white;
            padding: 30px;
            margin-bottom: 30px;
            background: rgba(255,255,255,0.1);
            border-radius: 15px;
            backdrop-filter: blur(10px);
        }
        .header h1 { font-size: 2.5em; margin-bottom: 10px; }
        .header p { opacity: 0.9; }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 15px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            transition: transform 0.3s;
        }
        .stat-card:hover { transform: translateY(-5px); }
        .stat-card .value { font-size: 2em; font-weight: bold; color: #667eea; }
        .stat-card .label { color: #666; margin-top: 10px; font-size: 0.9em; }
        .charts-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .chart-card {
            background: white;
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
        }
        .chart-card h3 { margin-bottom: 15px; color: #333; }
        .chart { width: 100%; height: 350px; }
        .section {
            background: white;
            border-radius: 15px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
        }
        .section h2 { color: #667eea; margin-bottom: 20px; padding-bottom: 10px; border-bottom: 2px solid #667eea; }
        .top-list { list-style: none; }
        .top-list li {
            padding: 15px;
            margin: 10px 0;
            background: #f8f9fa;
            border-radius: 10px;
            border-left: 4px solid #667eea;
        }
        .top-list .rank {
            display: inline-block;
            width: 30px;
            height: 30px;
            line-height: 30px;
            text-align: center;
            background: #667eea;
            color: white;
            border-radius: 50%;
            margin-right: 10px;
            font-weight: bold;
        }
        .top-list .content { color: #333; }
        .top-list .stats { color: #666; font-size: 0.85em; margin-top: 5px; }
        @media (max-width: 768px) {
            .charts-grid { grid-template-columns: 1fr; }
            .header h1 { font-size: 1.8em; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 微博数据分析报告</h1>
            <p>关键词：__KEYWORD__ | 生成时间：__GENERATE_TIME__</p>
        </div>
        <div class="stats-grid">
            <div class="stat-card"><div class="value">__TOTAL_WEIBO__</div><div class="label">总微博数</div></div>
            <div class="stat-card"><div class="value">__TOTAL_INTERACTION__</div><div class="label">总互动数</div></div>
            <div class="stat-card"><div class="value">__AVG_INTERACTION__</div><div class="label">平均互动数</div></div>
            <div class="stat-card"><div class="value">__MAX_INTERACTION__</div><div class="label">最高互动数</div></div>
        </div>
        <div class="charts-grid">
            <div class="chart-card"><h3>互动数据对比</h3><div id="chart-interaction" class="chart"></div></div>
            <div class="chart-card"><h3>互动构成比例</h3><div id="chart-pie" class="chart"></div></div>
            <div class="chart-card"><h3>按星期发布分布</h3><div id="chart-weekly" class="chart"></div></div>
            <div class="chart-card"><h3>24 小时发布分布</h3><div id="chart-hourly" class="chart"></div></div>
            <div id="chart-ip-container" class="chart-card"><h3>IP 属地 Top10</h3><div id="chart-ip" class="chart"></div></div>
            <div class="chart-card"><h3>热门话题 Top10</h3><div id="chart-topics" class="chart"></div></div>
        </div>
        <div id="chart-map-container" class="charts-grid" style="grid-template-columns: 1fr;">
            <div class="chart-card"><h3>🗺️ IP 属地空间分布</h3><div id="chart-map" style="width: 100%; height: 500px;"></div></div>
        </div>
        <div class="charts-grid">
            <div class="chart-card"><h3>☁️ 话题词云</h3><div id="chart-wordcloud" style="width: 100%; height: 400px;"></div></div>
        </div>
        <div id="chart-network-container" class="charts-grid" style="grid-template-columns: 1fr;">
            <div class="chart-card"><h3>🔗 转发关系网络</h3><div id="chart-network" style="width: 100%; height: 500px;"></div></div>
        </div>
        <div class="section"><h2>🏆 Top10 热门微博</h2><ul class="top-list" id="top10-list"></ul></div>
        <div class="section"><h2>🔥 热门话题</h2><ul class="top-list" id="topics-list"></ul></div>
    </div>
    <script>
        const chartData = __CHART_DATA__;
        function initChart(id, option) {
            const chart = echarts.init(document.getElementById(id));
            chart.setOption(option);
            window.addEventListener('resize', () => chart.resize());
        }
        initChart('chart-interaction', {
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: chartData.interaction_comparison?.labels || [] },
            yAxis: { type: 'value' },
            series: [{ type: 'bar', data: chartData.interaction_comparison?.values || [], itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#667eea' }, { offset: 1, color: '#764ba2' }]) } }]
        });
        initChart('chart-pie', {
            tooltip: { trigger: 'item' },
            series: [{ type: 'pie', radius: '50%', data: (chartData.interaction_pie?.labels || []).map((label, i) => ({ name: label, value: chartData.interaction_pie?.values[i] || 0 })) }]
        });
        initChart('chart-weekly', {
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: chartData.weekly_distribution?.labels || [] },
            yAxis: { type: 'value' },
            series: [{ type: 'bar', data: chartData.weekly_distribution?.values || [], itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#f093fb' }, { offset: 1, color: '#f5576c' }]) } }]
        });
        initChart('chart-hourly', {
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: chartData.hourly_distribution?.labels || [] },
            yAxis: { type: 'value' },
            series: [{ type: 'line', smooth: true, data: chartData.hourly_distribution?.values || [], areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(102, 126, 234, 0.5)' }, { offset: 1, color: 'rgba(118, 75, 162, 0.1)' }]) }, itemStyle: { color: '#667eea' } }]
        });
        if (chartData.ip_distribution && chartData.ip_distribution.labels && chartData.ip_distribution.labels.length > 0) {
            initChart('chart-ip', {
                tooltip: { trigger: 'item' },
                xAxis: { type: 'category', data: chartData.ip_distribution.labels, axisLabel: { rotate: 45 } },
                yAxis: { type: 'value' },
                series: [{ type: 'bar', data: chartData.ip_distribution.values, itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#4facfe' }, { offset: 1, color: '#00f2fe' }]) } }]
            });
        }
        initChart('chart-topics', {
            tooltip: { trigger: 'item' },
            xAxis: { type: 'category', data: chartData.hot_topics?.labels || [], axisLabel: { rotate: 45 } },
            yAxis: { type: 'value' },
            series: [{ type: 'bar', data: chartData.hot_topics?.values || [], itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#fa709a' }, { offset: 1, color: '#fee140' }]) } }]
        });
        const mapData = __MAP_DATA__;
        if (mapData && mapData.length > 0) {
            const mapChart = echarts.init(document.getElementById('chart-map'));
            mapChart.setOption({
                tooltip: { trigger: 'item', formatter: '{b}<br/>微博数: {c}' },
                visualMap: { min: 0, max: Math.max(...mapData.map(d => d.value)), left: 'left', top: 'bottom', text: ['高', '低'], calculable: true, inRange: { color: ['#e0f3f8', '#abd9e9', '#74add1', '#4575b4', '#313695'] } },
                series: [{ name: 'IP属地', type: 'map', map: 'china', roam: true, label: { show: true, fontSize: 10 }, data: mapData }]
            });
            window.addEventListener('resize', () => mapChart.resize());
        } else {
            document.getElementById('chart-map-container').style.display = 'none';
            document.getElementById('chart-ip-container').style.display = 'none';
        }
        const wordcloudData = __WORDCLOUD_DATA__;
        if (wordcloudData && wordcloudData.length > 0) {
            const wcChart = echarts.init(document.getElementById('chart-wordcloud'));
            wcChart.setOption({
                tooltip: { trigger: 'item', formatter: '{b}: {c}' },
                series: [{
                    type: 'wordCloud',
                    shape: 'circle',
                    left: 'center',
                    top: 'center',
                    width: '90%',
                    height: '90%',
                    sizeRange: [14, 60],
                    rotationRange: [-45, 45],
                    rotationStep: 15,
                    gridSize: 8,
                    drawOutOfBound: false,
                    textStyle: {
                        fontFamily: 'sans-serif',
                        fontWeight: 'bold',
                        color: function () {
                            const colors = ['#667eea', '#764ba2', '#f093fb', '#f5576c', '#4facfe', '#00f2fe', '#fa709a', '#fee140'];
                            return colors[Math.floor(Math.random() * colors.length)];
                        }
                    },
                    data: wordcloudData.map(d => ({ name: d.name, value: d.value }))
                }]
            });
            window.addEventListener('resize', () => wcChart.resize());
        } else {
            document.getElementById('chart-wordcloud').innerHTML = '<p style="text-align:center;padding:50px;color:#999;">暂无话题数据</p>';
        }
        const networkData = __NETWORK_DATA__;
        if (networkData && networkData.nodes && networkData.nodes.length > 0) {
            const networkChart = echarts.init(document.getElementById('chart-network'));
            const categories = [
                { name: '转发用户' },
                { name: '原微博' }
            ];
            networkChart.setOption({
                tooltip: { trigger: 'item', formatter: '{b}' },
                legend: { data: categories.map(c => c.name), top: 10 },
                series: [{
                    type: 'graph',
                    layout: 'force',
                    data: networkData.nodes.map(n => ({
                        name: n.name,
                        category: n.category,
                        symbolSize: n.category === 1 ? 40 : 20,
                        itemStyle: { color: n.category === 1 ? '#f5576c' : '#667eea' }
                    })),
                    links: networkData.links.map(l => ({ source: l.source, target: l.target })),
                    categories: categories,
                    roam: true,
                    label: { show: true, position: 'right', fontSize: 10 },
                    force: { repulsion: 200, edgeLength: 80 },
                    lineStyle: { color: '#aaa', curveness: 0.1 }
                }]
            });
            window.addEventListener('resize', () => networkChart.resize());
        } else {
            document.getElementById('chart-network-container').style.display = 'none';
        }
        const top10Data = __TOP10_DATA__;
        const top10List = document.getElementById('top10-list');
        top10Data.forEach((item, index) => {
            const li = document.createElement('li');
            li.innerHTML = `<span class="rank">${index + 1}</span><span class="content"><strong>${item.user || '未知'}</strong>: ${(item.content || '').substring(0, 80)}${(item.content || '').length > 80 ? '...' : ''}</span><div class="stats">转发：${item.reposts || 0} | 评论：${item.comments || 0} | 点赞：${item.likes || 0} | 总计：${item.total || 0}</div>`;
            top10List.appendChild(li);
        });
        const topicsData = __TOPICS_DATA__;
        const topicsList = document.getElementById('topics-list');
        Object.entries(topicsData || {}).slice(0, 10).forEach(([topic, count], index) => {
            const li = document.createElement('li');
            li.innerHTML = `<span class="rank">${index + 1}</span><span class="content">${topic}</span><div class="stats">${count} 次提及</div>`;
            topicsList.appendChild(li);
        });
    </script>
</body>
</html>'''


def generate_html_report(data: Dict, charts: Dict, network_data: Dict, output_path: str):
    """生成 HTML 交互报告"""
    
    stats = data.get('基础统计', {})
    top10 = data.get('互动分析', {}).get('top10_微博', [])
    topics = data.get('内容分析', {}).get('热门话题', {})
    keyword = data.get('关键词', '')

    html_content = HTML_TEMPLATE
    html_content = html_content.replace('__KEYWORD__', keyword)
    html_content = html_content.replace('__GENERATE_TIME__', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    html_content = html_content.replace('__TOTAL_WEIBO__', str(stats.get('总微博数', 0)))
    html_content = html_content.replace('__TOTAL_INTERACTION__', str(stats.get('总互动数', 0)))
    html_content = html_content.replace('__AVG_INTERACTION__', str(stats.get('平均互动数', 0)))
    html_content = html_content.replace('__MAX_INTERACTION__', str(stats.get('最大互动数', 0)))

    charts_json = json.dumps(charts, ensure_ascii=False)
    html_content = html_content.replace('__CHART_DATA__', charts_json)

    map_data = generate_map_data(data)
    html_content = html_content.replace('__MAP_DATA__', json.dumps(map_data, ensure_ascii=False))

    wordcloud_data = generate_wordcloud_data(data)
    html_content = html_content.replace('__WORDCLOUD_DATA__', json.dumps(wordcloud_data, ensure_ascii=False))

    html_content = html_content.replace('__NETWORK_DATA__', json.dumps(network_data, ensure_ascii=False))

    top10_json = []
    for wb in top10:
        top10_json.append({
            'user': wb.get('用户昵称', '未知'),
            'content': wb.get('微博正文', ''),
            'reposts': wb.get('转发数', 0),
            'comments': wb.get('评论数', 0),
            'likes': wb.get('点赞数', 0),
            'total': wb.get('总互动数', 0)
        })
    html_content = html_content.replace('__TOP10_DATA__', json.dumps(top10_json, ensure_ascii=False))
    html_content = html_content.replace('__TOPICS_DATA__', json.dumps(topics, ensure_ascii=False))

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)


def generate_chart_data(data: Dict) -> Dict:
    """生成图表所需的数据"""
    charts = {}

    if '基础统计' in data:
        stats = data['基础统计']
        charts['interaction_comparison'] = {
            'labels': ['转发', '评论', '点赞'],
            'values': [stats.get('总转发数', 0), stats.get('总评论数', 0), stats.get('总点赞数', 0)],
            'title': '互动数据对比'
        }

    if '互动分析' in data and '互动构成' in data['互动分析']:
        interaction = data['互动分析']['互动构成']
        charts['interaction_pie'] = {
            'labels': list(interaction.keys()),
            'values': list(interaction.values()),
            'title': '互动构成比例'
        }

    if '时间分析' in data and '按星期统计' in data['时间分析']:
        weekly = data['时间分析']['按星期统计']
        charts['weekly_distribution'] = {
            'labels': list(weekly.keys()),
            'values': [weekly[d]['发布数量'] for d in weekly.keys()],
            'avg_interaction': [weekly[d]['平均互动数'] for d in weekly.keys()],
            'title': '按星期发布分布'
        }

    if '时间分析' in data and '按小时分布' in data['时间分析']:
        hourly = data['时间分析']['按小时分布']
        hours = sorted([int(h) for h in hourly.keys()])
        charts['hourly_distribution'] = {
            'labels': [f"{h}点" for h in hours],
            'values': [hourly.get(h, hourly.get(str(h), 0)) for h in hours],
            'title': '24 小时发布分布'
        }

    if '地域分析' in data and 'IP 属地分布' in data['地域分析']:
        ip_data = data['地域分析']['IP 属地分布']
        items = list(ip_data.items())[:10]
        charts['ip_distribution'] = {
            'labels': [item[0] for item in items],
            'values': [item[1] for item in items],
            'title': 'IP 属地 Top10'
        }

    if '内容分析' in data and '热门话题' in data['内容分析']:
        topic_data = data['内容分析']['热门话题']
        items = list(topic_data.items())[:10]
        charts['hot_topics'] = {
            'labels': [item[0].replace('#', '') for item in items],
            'values': [item[1] for item in items],
            'title': '热门话题 Top10'
        }

    return charts


PROVINCE_MAP = {
    '北京': '北京', '北京市': '北京',
    '天津': '天津', '天津市': '天津',
    '上海': '上海', '上海市': '上海',
    '重庆': '重庆', '重庆市': '重庆',
    '河北': '河北', '河北省': '河北',
    '山西': '山西', '山西省': '山西',
    '辽宁': '辽宁', '辽宁省': '辽宁',
    '吉林': '吉林', '吉林省': '吉林',
    '黑龙江': '黑龙江',
    '江苏': '江苏', '江苏省': '江苏',
    '浙江': '浙江', '浙江省': '浙江',
    '安徽': '安徽', '安徽省': '安徽',
    '福建': '福建', '福建省': '福建',
    '江西': '江西', '江西省': '江西',
    '山东': '山东', '山东省': '山东',
    '河南': '河南', '河南省': '河南',
    '湖北': '湖北', '湖北省': '湖北',
    '湖南': '湖南', '湖南省': '湖南',
    '广东': '广东', '广东省': '广东',
    '海南': '海南', '海南省': '海南',
    '四川': '四川', '四川省': '四川',
    '贵州': '贵州', '贵州省': '贵州',
    '云南': '云南', '云南省': '云南',
    '陕西': '陕西', '陕西省': '陕西',
    '甘肃': '甘肃', '甘肃省': '甘肃',
    '青海': '青海', '青海省': '青海',
    '台湾': '台湾', '台湾省': '台湾',
    '内蒙古': '内蒙古',
    '广西': '广西',
    '西藏': '西藏',
    '宁夏': '宁夏',
    '新疆': '新疆',
    '香港': '香港',
    '澳门': '澳门',
}


def generate_map_data(data: Dict) -> List[Dict]:
    """生成地图可视化数据"""
    map_data = []
    
    if '地域分析' not in data or 'IP 属地分布' not in data['地域分析']:
        return map_data
    
    ip_data = data['地域分析']['IP 属地分布']
    province_count = {}
    
    for ip, count in ip_data.items():
        ip_str = str(ip).strip()
        province = None
        
        for key, value in PROVINCE_MAP.items():
            if ip_str.startswith(key) or key in ip_str:
                province = value
                break
        
        if province:
            province_count[province] = province_count.get(province, 0) + count
    
    for province, count in province_count.items():
        map_data.append({'name': province, 'value': count})
    
    return sorted(map_data, key=lambda x: x['value'], reverse=True)


def generate_wordcloud_data(data: Dict) -> List[Dict]:
    """生成词云数据"""
    wordcloud_data = []
    
    if '内容分析' in data:
        content = data['内容分析']
        
        if '热门话题' in content:
            for topic, count in content['热门话题'].items():
                topic_clean = topic.replace('#', '').strip()
                if topic_clean:
                    wordcloud_data.append({'name': topic_clean, 'value': count})
    
    return sorted(wordcloud_data, key=lambda x: x['value'], reverse=True)[:50]


def generate_retweet_network_data(df: pd.DataFrame) -> Dict:
    """生成转发网络数据"""
    network = {'nodes': [], 'links': []}
    
    if 'retweet_id' not in df.columns:
        return network
    
    retweet_df = df[df['retweet_id'].notna() & (df['retweet_id'] != '')]
    
    if retweet_df.empty:
        return network
    
    user_nodes = {}
    links = []
    
    for _, row in retweet_df.iterrows():
        retweet_id = str(row.get('retweet_id', '')).strip()
        if not retweet_id:
            continue
        
        user_name = str(row.get('用户昵称', '未知')).strip()
        user_id = str(row.get('user_id', '')).strip()
        
        if user_name and user_name not in user_nodes:
            user_nodes[user_name] = {
                'id': user_id or user_name,
                'name': user_name,
                'category': 0
            }
        
        retweet_user_name = f"原博_{retweet_id[:8]}"
        if retweet_user_name not in user_nodes:
            user_nodes[retweet_user_name] = {
                'id': retweet_id,
                'name': retweet_user_name,
                'category': 1
            }
        
        links.append({
            'source': user_name,
            'target': retweet_user_name
        })
    
    network['nodes'] = list(user_nodes.values())[:100]
    network['links'] = links[:100]
    
    return network


def analyze_weibo_data(csv_path: str, output_dir: str, keyword: str = "") -> Dict[str, Any]:
    """
    分析微博数据并生成报告
    
    参数:
        csv_path: CSV 文件路径
        output_dir: 输出目录
        keyword: 关键词
    
    返回:
        分析结果字典
    """
    print(f"[Analyzer] 正在加载数据：{csv_path}", flush=True)
    df = load_csv(csv_path)
    
    print("[Analyzer] 正在标准化列名...", flush=True)
    df = normalize_columns(df)
    
    print("[Analyzer] 正在清洗数据...", flush=True)
    df = clean_data(df)
    
    print("[Analyzer] 正在执行分析...", flush=True)
    stats = basic_statistics(df)
    interaction = interaction_analysis(df)
    time_a = time_analysis(df)
    geo_a = geography_analysis(df)
    user_a = user_analysis(df)
    content_a = content_analysis(df)
    
    result = {
        '关键词': keyword,
        '基础统计': stats,
        '互动分析': interaction,
        '时间分析': time_a,
        '地域分析': geo_a,
        '用户分析': user_a,
        '内容分析': content_a,
    }
    
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    md_report = generate_markdown_report(stats, interaction, time_a, geo_a, user_a, content_a, keyword)
    md_path = os.path.join(output_dir, f"analysis_report_{timestamp}.md")
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_report)
    print(f"[Analyzer] Markdown 报告已保存：{md_path}", flush=True)
    
    json_path = os.path.join(output_dir, f"analysis_data_{timestamp}.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"[Analyzer] 分析数据已保存：{json_path}", flush=True)
    
    charts = generate_chart_data(result)
    network_data = generate_retweet_network_data(df)
    html_path = os.path.join(output_dir, f"analysis_report_{timestamp}.html")
    generate_html_report(result, charts, network_data, html_path)
    print(f"[Analyzer] HTML 报告已保存：{html_path}", flush=True)
    
    return result
