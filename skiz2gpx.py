import zipfile
import csv
import sys
from datetime import datetime
from io import TextIOWrapper
import os

DUTCH_MONTHS = [
    'januari', 'februari', 'maart', 'april', 'mei', 'juni',
    'juli', 'augustus', 'september', 'oktober', 'november', 'december'
]

GPX_HEADER_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="SkizConverter"
    xmlns="http://www.topografix.com/GPX/1/1"
    xmlns:gpxtpx="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">
  <trk>
    <name>{track_name}</name>
    <type>Snowboard</type>
    <trkseg>"""

GPX_FOOTER = """    </trkseg>
  </trk>
</gpx>"""


def _decode_csv(reader):
    # skiz CSVs don't have headers.  The format is more or less:
    # See: https://github.com/alexbelgium/gpx_to_skiz
    #
    # IFIELD   TIMET_TIME,"","%lld"  # Time in unix
    # IFIELD   LAT_DECIMAL,"", "%.6f"    # Latitude
    # IFIELD   LON_DECIMAL,"", "%.6f"    # Longitude
    # IFIELD   ALT_METERS,"","%.2f"      # Altitude in meters
    # IFIELD   PATH_COURSE,"","%f"       # Bearing
    # IFIELD   PATH_SPEED,"", "%.6f"     # Path speed
    # IFIELD   GPS_VDOP,"","%f"          # GPS precision
    # IFIELD   CONSTANT,"0.000000","%s"  # ???
    gpx_points = []
    track_date = None
    for row in reader:
        # Check for standard column count (Lat, Lon, Alt, Time, ...)
        if not row or len(row) < 6:
            print(f"Skipping. Not enough columns: {row}")
            continue

        # Parse Data
        timestamp = float(row[0].strip())
        lat = row[1].strip()
        lon = row[2].strip()
        alt = row[3].strip()
        # bearing = row[4].strip()
        speed = row[5].strip()  # Should be m/s?
        # precision = row[6].strip()

        # Convert to ISO 8601 UTC time
        dt = datetime.utcfromtimestamp(timestamp)
        iso_time = dt.strftime('%Y-%m-%dT%H:%M:%SZ')

        # Capture the date from the first valid point
        if track_date is None:
            track_date = dt

        # Create GPX Point
        gpx_points.append(
            f'      <trkpt lat="{lat}" lon="{lon}">\n'
            f'        <ele>{alt}</ele>\n'
            f'        <time>{iso_time}</time>\n'
            f'        <extensions>\n'
            f'          <gpxtpx:TrackPointExtension>\n'
            f'            <gpxtpx:speed>{speed}</gpxtpx:speed>\n'
            f'          </gpxtpx:TrackPointExtension>\n'
            f'        </extensions>\n'
            f'      </trkpt>'
        )
    return gpx_points, track_date


def skiz_to_gpx(skiz_path, gpx_path):
    try:
        with zipfile.ZipFile(skiz_path, 'r') as z:
            # A SKIZ is a zip file with a Nodes.csv + other stuff.
            if 'Nodes.csv' not in z.namelist():
                print("Error: Nodes.csv not found in the .skiz file.")
                return

            with z.open('Nodes.csv') as f:
                reader = csv.reader(TextIOWrapper(f, 'utf-8'))
                gpx_points, track_date = _decode_csv(reader)

        if not gpx_points:
            print("Error: No valid data points found to convert.")
            return

        # Build track name from the date of the first data point
        if track_date:
            dutch_month = DUTCH_MONTHS[track_date.month - 1]
            track_name = f"Snowboardtrack - {track_date.day} {dutch_month} {track_date.year}"
        else:
            track_name = "Snowboardtrack"

        # Write the output gpx file.
        with open(gpx_path, 'w') as out:
            out.write(GPX_HEADER_TEMPLATE.format(track_name=track_name) + "\n")
            out.write("\n".join(gpx_points))
            out.write("\n" + GPX_FOOTER)

        print(f"Success! Created {gpx_path} with {len(gpx_points)} points.")

    except Exception as e:
        print(f"Error processing file: {e}")
        return


SKIZ_DIR = "skiz"
GPX_DIR = "gpx"


def main():
    if len(sys.argv) == 3:
        skiz_to_gpx(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1].endswith(".skiz"):
        skiz_to_gpx(sys.argv[1], os.path.basename(sys.argv[1]) + ".gpx")
    else:
        # Batch mode: convert all .skiz files in SKIZ_DIR to GPX_DIR
        if not os.path.isdir(SKIZ_DIR):
            print(f"Error: Input directory '{SKIZ_DIR}' not found.")
            return

        os.makedirs(GPX_DIR, exist_ok=True)

        skiz_files = [f for f in os.listdir(SKIZ_DIR) if f.endswith(".skiz")]
        if not skiz_files:
            print(f"No .skiz files found in '{SKIZ_DIR}'.")
            return

        print(f"Found {len(skiz_files)} .skiz file(s). Converting...")
        for filename in skiz_files:
            skiz_path = os.path.join(SKIZ_DIR, filename)
            gpx_filename = os.path.splitext(filename)[0] + ".gpx"
            gpx_path = os.path.join(GPX_DIR, gpx_filename)
            print(f"  {filename} -> {gpx_path}")
            skiz_to_gpx(skiz_path, gpx_path)


if __name__ == "__main__":
    main()