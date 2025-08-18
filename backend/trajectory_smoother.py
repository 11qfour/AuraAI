import numpy as np
from scipy.interpolate import splprep, splev
from typing import List, Dict, Tuple
import cv2

class TrajectorySmoother:
    """Сглаживание траекторий движения людей"""
    
    def __init__(self, smoothness_factor: float = 0.1):
        """
        Args:
            smoothness_factor: Коэффициент плавности (0.01 - очень плавно, 1.0 - почти прямые)
        """
        self.smoothness_factor = max(0.01, min(1.0, smoothness_factor))
        print(f"🎨 TrajectorySmoother инициализирован с плавностью: {self.smoothness_factor}")
    
    def smooth_trajectory(self, trajectory: List[Dict], traj_id: str = "unknown") -> List[Dict]:
        """
        Сглаживает траекторию движения

        Args:
            trajectory: Список точек траектории [{'x': x, 'y': y, 'frame': frame}, ...]
            traj_id: Идентификатор траектории для отладки

        Returns:
            Сглаженная траектория с интерполированными точками
        """
        print(f"📈 Обрабатываем траекторию {traj_id}, точек: {len(trajectory)}")
        if len(trajectory) < 3:
            print(f"⚠️ Недостаточно точек для сглаживания: {len(trajectory)}")
            return trajectory

        try:
            # Проверяем и фильтруем валидные точки
            valid_points = []
            for point in trajectory:
                if isinstance(point, dict) and 'x' in point and 'y' in point:
                    try:
                        x = float(point['x'])
                        y = float(point['y'])
                        if not (np.isnan(x) or np.isnan(y) or np.isinf(x) or np.isinf(y)):
                            valid_points.append(point)
                    except (ValueError, TypeError):
                        continue

            if len(valid_points) < 3:
                print(f"⚠️ Недостаточно валидных точек: {len(valid_points)}")
                return trajectory

            # Удаляем дублирующиеся последовательные точки
            deduped_points = [valid_points[0]]
            for i in range(1, len(valid_points)):
                prev_point = deduped_points[-1]
                curr_point = valid_points[i]
                if (abs(float(curr_point['x']) - float(prev_point['x'])) > 1e-6 or
                    abs(float(curr_point['y']) - float(prev_point['y'])) > 1e-6):
                    deduped_points.append(curr_point)
                else:
                    print(f"⚠️ Пропущена дублирующаяся точка в траектории {traj_id}: {curr_point}")

            if len(deduped_points) < 3:
                print(f"⚠️ После удаления дубликатов недостаточно точек: {len(deduped_points)}")
                return trajectory

            # Извлекаем координаты
            x_coords = [float(point['x']) for point in deduped_points]
            y_coords = [float(point['y']) for point in deduped_points]

            # Проверяем уникальность координат
            if len(set(x_coords)) < 2 or len(set(y_coords)) < 2:
                print(f"⚠️ Одинаковые координаты: x_unique={len(set(x_coords))}, y_unique={len(set(y_coords))}")
                return trajectory

            # Проверяем диапазон и количество точек для B-spline
            x_range = max(x_coords) - min(x_coords)
            y_range = max(y_coords) - min(y_coords)
            if len(deduped_points) < 4 or x_range < 1 or y_range < 1:
                print(f"⚠️ Условия для B-spline не выполнены: точек={len(deduped_points)}, x_range={x_range}, y_range={y_range}")
                # Линейная интерполяция
                num_points = len(deduped_points) * 2
                t = np.linspace(0, 1, len(deduped_points))
                t_new = np.linspace(0, 1, num_points)
                x_new = np.interp(t_new, t, x_coords)
                y_new = np.interp(t_new, t, y_coords)

                smoothed_trajectory = []
                for i in range(num_points):
                    if i == 0:
                        frame = deduped_points[0].get('frame', 0)
                        timestamp = deduped_points[0].get('timestamp', 0)
                    elif i == num_points - 1:
                        frame = deduped_points[-1].get('frame', 0)
                        timestamp = deduped_points[-1].get('timestamp', 0)
                    else:
                        progress = i / (num_points - 1)
                        frame = int(deduped_points[0].get('frame', 0) + progress * (deduped_points[-1].get('frame', 0) - deduped_points[0].get('frame', 0)))
                        timestamp = deduped_points[0].get('timestamp', 0) + progress * (deduped_points[-1].get('timestamp', 0) - deduped_points[0].get('timestamp', 0))

                    smoothed_trajectory.append({
                        'x': int(x_new[i]),
                        'y': int(y_new[i]),
                        'frame': frame,
                        'timestamp': timestamp
                    })

                print(f"🔄 Линейная интерполяция: {len(deduped_points)} → {len(smoothed_trajectory)} точек")
                return smoothed_trajectory

            # Проверяем минимальное расстояние между точками
            distances = np.sqrt(np.diff(x_coords)**2 + np.diff(y_coords)**2)
            if np.any(distances < 0.1):  # Увеличен порог
                print(f"⚠️ Точки слишком близко: min_distance={np.min(distances)}, первые 5 точек: {deduped_points[:5]}")
                # Линейная интерполяция
                num_points = len(deduped_points) * 2
                t = np.linspace(0, 1, len(deduped_points))
                t_new = np.linspace(0, 1, num_points)
                x_new = np.interp(t_new, t, x_coords)
                y_new = np.interp(t_new, t, y_coords)

                smoothed_trajectory = []
                for i in range(num_points):
                    if i == 0:
                        frame = deduped_points[0].get('frame', 0)
                        timestamp = deduped_points[0].get('timestamp', 0)
                    elif i == num_points - 1:
                        frame = deduped_points[-1].get('frame', 0)
                        timestamp = deduped_points[-1].get('timestamp', 0)
                    else:
                        progress = i / (num_points - 1)
                        frame = int(deduped_points[0].get('frame', 0) + progress * (deduped_points[-1].get('frame', 0) - deduped_points[0].get('frame', 0)))
                        timestamp = deduped_points[0].get('timestamp', 0) + progress * (deduped_points[-1].get('timestamp', 0) - deduped_points[0].get('timestamp', 0))

                    smoothed_trajectory.append({
                        'x': int(x_new[i]),
                        'y': int(y_new[i]),
                        'frame': frame,
                        'timestamp': timestamp
                    })

                print(f"🔄 Линейная интерполяция: {len(deduped_points)} → {len(smoothed_trajectory)} точек")
                return smoothed_trajectory

            # B-spline интерполяция
            t = np.linspace(0, 1, len(deduped_points))
            try:
                tck, u = splprep(
                    [x_coords, y_coords],
                    s=self.smoothness_factor * len(deduped_points),
                    k=min(3, len(deduped_points)-1),
                    per=False,
                    quiet=True
                )
            except Exception as spline_error:
                print(f"⚠️ Ошибка B-spline: {spline_error}, первые 5 точек: {deduped_points[:5]}")
                # Линейная интерполяция
                num_points = len(deduped_points) * 2
                t = np.linspace(0, 1, len(deduped_points))
                t_new = np.linspace(0, 1, num_points)
                x_new = np.interp(t_new, t, x_coords)
                y_new = np.interp(t_new, t, y_coords)

                smoothed_trajectory = []
                for i in range(num_points):
                    if i == 0:
                        frame = deduped_points[0].get('frame', 0)
                        timestamp = deduped_points[0].get('timestamp', 0)
                    elif i == num_points - 1:
                        frame = deduped_points[-1].get('frame', 0)
                        timestamp = deduped_points[-1].get('timestamp', 0)
                    else:
                        progress = i / (num_points - 1)
                        frame = int(deduped_points[0].get('frame', 0) + progress * (deduped_points[-1].get('frame', 0) - deduped_points[0].get('frame', 0)))
                        timestamp = deduped_points[0].get('timestamp', 0) + progress * (deduped_points[-1].get('timestamp', 0) - deduped_points[0].get('timestamp', 0))

                    smoothed_trajectory.append({
                        'x': int(x_new[i]),
                        'y': int(y_new[i]),
                        'frame': frame,
                        'timestamp': timestamp
                    })

                print(f"🔄 Линейная интерполяция: {len(deduped_points)} → {len(smoothed_trajectory)} точек")
                return smoothed_trajectory

            # Генерируем больше точек для плавности
            num_points = max(len(deduped_points) * 3, 50)
            u_new = np.linspace(0, 1, num_points)

            # Вычисляем сглаженные координаты
            smoothed_coords = splev(u_new, tck)
            x_smooth, y_smooth = smoothed_coords

            # Создаем сглаженную траекторию
            smoothed_trajectory = []
            for i in range(len(x_smooth)):
                if i == 0:
                    frame = deduped_points[0].get('frame', 0)
                    timestamp = deduped_points[0].get('timestamp', 0)
                elif i == len(x_smooth) - 1:
                    frame = deduped_points[-1].get('frame', 0)
                    timestamp = deduped_points[-1].get('timestamp', 0)
                else:
                    progress = i / (len(x_smooth) - 1)
                    frame = int(deduped_points[0].get('frame', 0) + progress * (deduped_points[-1].get('frame', 0) - deduped_points[0].get('frame', 0)))
                    timestamp = deduped_points[0].get('timestamp', 0) + progress * (deduped_points[-1].get('timestamp', 0) - deduped_points[0].get('timestamp', 0))

                smoothed_trajectory.append({
                    'x': int(x_smooth[i]),
                    'y': int(y_smooth[i]),
                    'frame': frame,
                    'timestamp': timestamp
                })

            print(f"✨ Траектория сглажена B-spline: {len(trajectory)} → {len(smoothed_trajectory)} точек")
            return smoothed_trajectory

        except Exception as e:
            print(f"⚠️ Общая ошибка сглаживания: {e}")
            return trajectory
 
    def _simple_smoothing(self, points: List[Dict]) -> List[Dict]:
        """Простое сглаживание как fallback"""
        try:
            if len(points) < 2:
                return points
            
            # Простое сглаживание: добавляем промежуточные точки
            smoothed = []
            for i in range(len(points) - 1):
                current = points[i]
                next_point = points[i + 1]
                
                # Добавляем текущую точку
                smoothed.append(current)
                
                # Добавляем промежуточную точку
                mid_x = (current['x'] + next_point['x']) // 2
                mid_y = (current['y'] + next_point['y']) // 2
                mid_frame = (current.get('frame', 0) + next_point.get('frame', 0)) // 2
                mid_timestamp = (current.get('timestamp', 0) + next_point.get('timestamp', 0)) / 2
                
                smoothed.append({
                    'x': mid_x,
                    'y': mid_y,
                    'frame': mid_frame,
                    'timestamp': mid_timestamp
                })
            
            # Добавляем последнюю точку
            smoothed.append(points[-1])
            
            print(f"🔄 Простое сглаживание: {len(points)} → {len(smoothed)} точек")
            return smoothed
            
        except Exception as e:
            print(f"⚠️ Ошибка простого сглаживания: {e}")
            return points
    
    def adjust_smoothness(self, new_smoothness: float):
        """Изменяет коэффициент плавности"""
        self.smoothness_factor = max(0.01, min(1.0, new_smoothness))
        print(f"🎛️ Плавность изменена на: {self.smoothness_factor}")
    
    def get_smoothness_info(self) -> Dict:
        """Возвращает информацию о текущих настройках плавности"""
        return {
            'smoothness_factor': self.smoothness_factor,
            'description': self._get_smoothness_description()
        }
    
    def _get_smoothness_description(self) -> str:
        """Описание уровня плавности"""
        if self.smoothness_factor < 0.05:
            return "Очень плавные линии"
        elif self.smoothness_factor < 0.2:
            return "Плавные линии"
        elif self.smoothness_factor < 0.5:
            return "Умеренно плавные линии"
        else:
            return "Почти прямые линии"
