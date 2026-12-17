# -*- coding: utf-8 -*-

import matplotlib
import six
import matplotlib.pyplot as plt
import io
import re


TLS_DAYS_PATTERN = r'(-?\d+\.\d) дн\.( \(!\))?'


def tls_days_color(days, untrusted, colors):
    thresholds = colors.get("tls_days", {})
    if days < 0:
        return colors.get("burgundy", "#A8324A")
    if untrusted or days < thresholds.get("red", 14):
        return colors["red"]
    if days < thresholds.get("yellow", 30):
        return colors["yellow"]
    return colors["green"]


def render_mpl_table(columns, data, latest_mks_version, colors, font_size=14,
                     header_color='#B4B4B3', row_colors=['#f1f1f2', 'w'], edge_color='w',
                     bbox=[0, 0, 1.5, 1.5], header_columns=0,
                     ax=None, **kwargs):
    mpl_table = ax.table(
        cellText=data, bbox=bbox,
        colLabels=columns, **kwargs,
        loc='center',
        cellLoc='center'
    )

    mpl_table.auto_set_font_size(False)
    mpl_table.set_fontsize(font_size)

    for k, cell in six.iteritems(mpl_table._cells):

        cell.set_edgecolor(edge_color)
        if k[0] == 0 or k[1] < header_columns:
            cell.set_text_props(weight='bold', color='w')
            cell.set_facecolor(header_color)
        else:
            cell.set_text_props(wrap=True)
            cell.set_facecolor(row_colors[k[0] % len(row_colors)])
            try:
                cell_data = data[k[0] - 1][k[1]]
                version_pattern = r'(?:rc-)?\d{1,2}\.\d{1,2}\.\d{1,2}'

                if cell_data == "fail" or cell_data == "?":
                    cell.set_facecolor(colors["red"])
                elif cell_data == "ok":
                    cell.set_facecolor(colors["green"])

                elif m := re.fullmatch(TLS_DAYS_PATTERN, cell_data):
                    days = float(m.group(1))
                    cell.set_facecolor(tls_days_color(days, bool(m.group(2)), colors))
                    if days < 0:
                        cell.set_text_props(color='w', weight='bold')

                elif latest_mks_version and re.fullmatch(version_pattern, cell_data):
                    if cell_data != latest_mks_version:
                        cell.set_facecolor(colors["yellow"])
                    else:
                        cell.set_facecolor(colors["green"])

            except Exception as ex:
                print(ex)

    return ax


def convert(header, data, latest_mks_version, colors):
    matplotlib.pyplot.switch_backend('Agg')

    fig, ax = plt.subplots(figsize=(18, 6))
    ax.axis('tight')
    ax.axis('off')

    ax = render_mpl_table(header, data, latest_mks_version, colors, ax=ax)

    buffer = io.BytesIO()

    plt.savefig(buffer, format='png', bbox_inches='tight')
    buffer.seek(0)

    image_data = buffer.read()

    plt.close(fig)
    buffer.close()

    return image_data
