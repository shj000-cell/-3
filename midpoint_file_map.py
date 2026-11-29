from math import *

import folium
import streamlit as st
from branca.colormap import LinearColormap

STATIONS = {}  
LINES = {}      

W_DIST = 1.0   
W_TRANS = 3.5   

def load_stations(filename):
    inputFile = open(filename, "r", encoding="utf-8")   
    header = inputFile.readline()                       

    for line in inputFile:                             
        line = line.strip()                             
        if line == "":
            continue
        parts = line.split(",")                         
        station_name = parts[0]
        latitude= float(parts[1])
        longitude = float(parts[2])
        STATIONS[station_name] = (latitude, longitude)

    inputFile.close()                                  



def distance(a, b):
    latitude1, longitude1 = STATIONS[a]
    latitude2, longitude2 = STATIONS[b]
    y= (latitude1 - latitude2) * 111
    x = (longitude1 - longitude2) * 88
    return math.sqrt(x ** 2 + y ** 2)


def get_lines(station):
    result = set()
    for line_name, names in LINES.items():
        if station in names:
            result.add(line_name)
    return result


def count_transfer(a, b):
    lines_a = get_lines(a)
    lines_b = get_lines(b)
    if lines_a & lines_b:                         
        return 0
    for la in lines_a:
        for lb in lines_b:
            if set(LINES[la]) & set(LINES[lb]):   
                return 1
    return 2


def get_total_score(row):
    return row["총점"]

def recommend(me, friend):
    rows = []
    for cand in STATIONS:
        d_me = distance(me, cand)
        d_fr = distance(friend, cand)
        dist = max(d_me, d_fr)
        trans = count_transfer(me, cand) + count_transfer(friend, cand)
        rows.append({
            "역": cand,
            "내 거리": d_me,
            "친구 거리": d_fr,
            "거리": dist,
            "환승": trans,
            "총점": W_DIST * dist + W_TRANS * trans,
        })

    rows.sort(key=get_total_score)
    return rows[:3]

def ask_station(prompt):
    while True:
        name = input(prompt).strip().replace(" ", "")
        if name.endswith("역") and name[:-1] in STATIONS:
            name = name[:-1]
        if name in STATIONS:
            return name
        print("  ※ 파일에 없는 역입니다. 사용 가능한 역:", ", ".join(sorted(STATIONS)))


def main():
    while True:
        filename = input("역 정보 파일 이름 (엔터 = stations.txt): ").strip()
        if filename == "":
            filename = "stations.txt"
        try:
            load_stations(filename)
            break
        except FileNotFoundError:
            print(f"  ※ '{filename}' 파일을 찾을 수 없습니다. 파이썬 파일과 같은 폴더에 있는지 확인하세요.")
    print(f"{len(STATIONS)}개 역을 불러왔습니다.\n")

    me = ask_station("내가 사는 역: ")
    friend = ask_station("친구가 사는 역: ")

    print(f"\n[점수 계산] 총점 = {W_DIST} × 거리점수 + {W_TRANS} × 환승점수 (낮을수록 좋음)")
    print(f"[추천 만남 장소 TOP 3]  {me}역 ↔ {friend}역")
    top3 = recommend(me, friend)
    for rank, r in enumerate(top3, 1):
        print(f"{rank}위 {r['역']}역 | 나 {r['내 거리']:.1f}km, 친구 {r['친구 거리']:.1f}km"
              f" | 환승 합 {r['환승']}회 | 총점 {r['총점']:.3f}")

    return me, friend, top3          


if __name__ == "__main__":
    result = main()                  


# ===============================================================
#  지도 그리기  ← midpoint_file.py 맨 아래에 그대로 이어 붙이는 부분
#  (folium 라이브러리 필요: 구글 코랩에는 이미 설치되어 있음)
#   - 점 색깔 : 더 멀리 가는 사람의 이동거리 (초록 = 가까움, 빨강 = 멂)
#   - 빨간 별 : 1위 추천 역 / 주황 깃발 : 2, 3위 / 파란 집·보라 사람 : 나·친구
#   - 점선    : 나·친구 집 → 1위 역 (직선)
# ===============================================================

def draw_map(me, friend, top3):
    best = top3[0]["역"]
    top_names = [r["역"] for r in top3]

    # 모든 역에 대해 '더 멀리 가는 사람의 거리' 계산 (점수의 거리 기준과 같음)
    far = {}
    for name in STATIONS:
        far[name] = max(distance(me, name), distance(friend, name))
    low = min(far.values())
    high = max(far.values())
    if high == low:
        high = low + 1

    color_map = LinearColormap(["green", "yellow", "red"], vmin=low, vmax=high,
                               caption="더 멀리 가는 사람의 이동거리 (km)  초록=가까움, 빨강=멂")

    m = folium.Map(location=STATIONS[best], zoom_start=11, tiles="OpenStreetMap")
    color_map.add_to(m)

    # 1) 나머지 후보 역: 거리에 따라 색칠한 원
    for name in STATIONS:
        if name == me or name == friend or name in top_names:
            continue
        folium.CircleMarker(
            STATIONS[name], radius=7, color=color_map(far[name]),
            fill=True, fill_opacity=0.85,
            tooltip=f"{name}역 | 먼 쪽 {far[name]:.1f}km",
        ).add_to(m)

    # 2) 나·친구 집 → 1위 역 점선
    folium.PolyLine([STATIONS[me], STATIONS[best]], color="blue", weight=5,
                    dash_array="8", tooltip=f"나 {distance(me, best):.1f}km").add_to(m)
    folium.PolyLine([STATIONS[friend], STATIONS[best]], color="purple", weight=5,
                    dash_array="8", tooltip=f"친구 {distance(friend, best):.1f}km").add_to(m)

    # 3) TOP 3 추천 역
    for rank, r in enumerate(top3, 1):
        if rank == 1:
            icon = folium.Icon(color="red", icon="star", prefix="fa")
        else:
            icon = folium.Icon(color="orange", icon="flag", prefix="fa")
        folium.Marker(
            STATIONS[r["역"]], icon=icon,
            tooltip=f"{rank}위 {r['역']}역",
            popup=folium.Popup(
                f"<b>{rank}위 {r['역']}역</b><br>나 {r['내 거리']:.1f}km / 친구 {r['친구 거리']:.1f}km"
                f"<br>환승 합 {r['환승']}회 / 총점 {r['총점']:.3f}", max_width=220),
        ).add_to(m)

    # 4) 나·친구 집
    folium.Marker(STATIONS[me], tooltip=f"나 ({me}역)",
                  icon=folium.Icon(color="blue", icon="home", prefix="fa")).add_to(m)
    folium.Marker(STATIONS[friend], tooltip=f"친구 ({friend}역)",
                  icon=folium.Icon(color="purple", icon="user", prefix="fa")).add_to(m)
    return m


if __name__ == "__main__":
    me, friend, top3 = result            # 위쪽 main()이 돌려준 결과
    my_map = draw_map(me, friend, top3)
    my_map.save("midpoint_map.html")     # 웹브라우저로 열 수 있는 지도 파일로 저장
    print("\n지도를 'midpoint_map.html' 파일로 저장했습니다. (더블클릭하면 웹브라우저로 열려요)")
    try:                                 # 주피터/코랩이면 바로 아래에 지도 표시
        from IPython.display import display
        display(my_map)
    except ImportError:
        pass
