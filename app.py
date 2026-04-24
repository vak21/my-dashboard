import dash
from dash import dcc, html, Input, Output
import plotly.express as px
import geopandas as gpd
import pandas as pd
import json


# app.py
import dash
from dash import dcc, html, Input, Output
import plotly.express as px
import geopandas as gpd
import pandas as pd
import json
import os
import gdown

# ======================
# 1. ЗАГРУЗКА ДАННЫХ (с Google Диска для больших файлов)
# ======================
print("Загрузка геоданных с Google Диска...")

# ID файла из вашей ссылки на Google Диск (замените на настоящий)
FILE_ID = "13CM1ngZkVQc0eTRKXvqACMI_5AI2UGNI"  # <-- ВСТАВЬТЕ СВОЙ ID
GPKG_URL = f"https://drive.google.com/uc?export=download&id={FILE_ID}"

# Временный путь, куда сохраним скачанный файл
temp_gpkg_path = "/tmp/municipal_districts.gpkg"

# Скачиваем только если файл ещё не сохранён (при «просыпании» можно не качать заново)
if not os.path.exists(temp_gpkg_path):
    gdown.download(GPKG_URL, temp_gpkg_path, quiet=False)
else:
    print("Файл геоданных уже существует, используем его.")

gdf = gpd.read_file(temp_gpkg_path)
gdf = gdf.to_crs('EPSG:4326')

print("Загрузка данных из Excel...")
df_values = pd.read_excel('info_table.xlsx')  # Excel лежит рядом с приложением

print("Соединение данных...")
gdf['territory_id'] = gdf['territory_id'].astype(int)
merged_gdf = gdf.merge(df_values, on='territory_id')


# Создание GeoJSON (оптимизировано с __geo_interface__)
print("Создание GeoJSON...")
geojson_data = merged_gdf.__geo_interface__
for feature in geojson_data['features']:
    feature['id'] = feature['properties']['feature_id']

# Словарь перевода показателей
INDICATOR_NAMES = {'PD': 'Дистанция власти',
    'MF': 'Маскулинность / феминность',
    'COL': 'Коллективизм / индивидуализм',
    'UA': 'Избегание неопределенности',
    'LTO': 'Долгосрочность целеполагания',
    'IND': 'Допустимость удовлетворения желаний'
}

# Список доступных показателей
available_indicators = list(INDICATOR_NAMES.keys())
existing_indicators = [col for col in available_indicators if col in merged_gdf.columns]
if not existing_indicators:
    raise ValueError("Ни один из указанных показателей не найден в Excel-файле")
print("Доступные показатели:", existing_indicators)

initial_indicator = existing_indicators[0]

# ======================
# 2. ФУНКЦИЯ ДЛЯ ПОСТРОЕНИЯ ФИГУРЫ
# ======================
def create_figure(indicator):
    """
    Создаёт карту для выбранного показателя.
    Подсказка при наведении отображает русское название показателя и название муниципалитета.
    """
    plot_df = merged_gdf.copy()
    customdata = plot_df[['municipal_district_name', indicator]].values

    # Получаем русское название показателя
    indicator_ru = INDICATOR_NAMES.get(indicator, indicator)

    fig = px.choropleth_mapbox(
        plot_df,
        geojson=geojson_data,
        locations='feature_id',
        color=indicator,
        color_continuous_scale="Viridis",
        range_color=(plot_df[indicator].min(), plot_df[indicator].max()),
        mapbox_style="carto-positron",
        zoom=5,
        center={"lat": 64.0, "lon": 100.0},
        opacity=0.7,
        labels={indicator: indicator_ru}   # русская подпись для цветовой шкалы
    )

    # Настройка всплывающей подсказки с русскими названиями
    fig.update_traces(
        hovertemplate=(
            '<b>%{customdata[0]}</b><br>' +
            f'{indicator_ru}: %{{customdata[1]:.2f}}<extra></extra>'
        ),
        customdata=customdata
    )

    fig.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
    return fig

# ======================
# 3. ИНИЦИАЛИЗАЦИЯ DASH
# ======================
app = dash.Dash(__name__)
server = app.server

# Формируем options для dropdown с русскими названиями
dropdown_options = [
    {'label': INDICATOR_NAMES[ind], 'value': ind}
    for ind in existing_indicators
]

app.layout = html.Div([
    #html.H1("Интерактивная карта регионов РФ", style={'textAlign': 'center'}),

    html.Div([
        html.Label("Выберите показатель:", style={'fontSize': 18, 'marginRight': 10}),
        dcc.Dropdown(
            id='indicator-dropdown',
            options=dropdown_options,
            value=initial_indicator,
            clearable=False,
            style={'width': '350px', 'display': 'inline-block'}  # чуть шире для длинных названий
        )
    ], style={'textAlign': 'center', 'marginBottom': 20}),

    dcc.Graph(id='choropleth-map', figure=create_figure(initial_indicator)),
    html.Div(id='click-output', style={'marginTop': 20, 'textAlign': 'center', 'fontSize': 18})
])

# ======================
# 4. CALLBACK ДЛЯ ОБНОВЛЕНИЯ КАРТЫ
# ======================
@app.callback(
    Output('choropleth-map', 'figure'),
    Input('indicator-dropdown', 'value')
)
def update_map(selected_indicator):
    print(f"Обновление карты для показателя: {selected_indicator} ({INDICATOR_NAMES[selected_indicator]})")
    return create_figure(selected_indicator)

# ======================
# 5. CALLBACK ДЛЯ КЛИКА
# ======================
@app.callback(
    Output('click-output', 'children'),
    Input('choropleth-map', 'clickData')
)
def display_click_data(clickData):
    if clickData is None:
        return "👆 Нажмите на любой регион, чтобы увидеть его название."

    try:
        point = clickData['points'][0]
        if 'customdata' in point and point['customdata'] is not None:
            mun_name = point['customdata'][0]
            return f"Вы нажали на: {mun_name}"
        else:
            feature_id = point.get('location', 'неизвестно')
            return f"Вы нажали на регион с ID: {feature_id}"
    except Exception as e:
        return "Не удалось определить название региона."

# ======================
# 6. ЗАПУСК
# ======================
if __name__ == '__main__':
    app.run(debug=True)