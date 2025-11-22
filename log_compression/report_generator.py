
def generate_html_report(results, output_file="benchmark_report.html"):
    """Generate HTML report with Chart.js graphs."""
    
    # Prepare data for charts
    labels = [r['name'] for r in results]
    ratios = [r['ratio'] * 100 for r in results]
    comp_times = [r['compress_time'] for r in results]
    decomp_times = [r['decompress_time'] for r in results]
    
    html = """
<!DOCTYPE html>
<html>
<head>
    <title>Log Compression Benchmark</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body { font-family: sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .chart-container { position: relative; height: 300px; margin-bottom: 40px; }
        h1 { text-align: center; }
        .stats { margin-top: 20px; border-collapse: collapse; width: 100%; }
        .stats th, .stats td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        .stats th { background-color: #f2f2f2; }
    </style>
</head>
<body>
    <h1>Log Compression Benchmark Results</h1>
    
    <div class="chart-container">
        <canvas id="ratioChart"></canvas>
    </div>
    
    <div class="chart-container">
        <canvas id="timeChart"></canvas>
    </div>

    <h2>Detailed Statistics</h2>
    <table class="stats">
        <tr>
            <th>Compressor</th>
            <th>Ratio (%)</th>
            <th>Compress Time (s)</th>
            <th>Decompress Time (s)</th>
        </tr>
"""
    
    for r in results:
        html += "<tr><td>{}</td><td>{:.2f}%</td><td>{:.3f}</td><td>{:.3f}</td></tr>".format(
            r['name'], r['ratio'] * 100, r['compress_time'], r['decompress_time']
        )
        
    html += """
    </table>

    <script>
        const labels = """ + str(labels) + """;
        
        new Chart(document.getElementById('ratioChart'), {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Compression Ratio (% of original size - Lower is Better)',
                    data: """ + str(ratios) + """,
                    backgroundColor: 'rgba(54, 162, 235, 0.5)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true } }
            }
        });

        new Chart(document.getElementById('timeChart'), {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Compression Time (s)',
                    data: """ + str(comp_times) + """,
                    backgroundColor: 'rgba(255, 99, 132, 0.5)',
                    borderColor: 'rgba(255, 99, 132, 1)',
                    borderWidth: 1
                }, {
                    label: 'Decompression Time (s)',
                    data: """ + str(decomp_times) + """,
                    backgroundColor: 'rgba(75, 192, 192, 0.5)',
                    borderColor: 'rgba(75, 192, 192, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true } }
            }
        });
    </script>
</body>
</html>
"""
    
    with open(output_file, 'w') as f:
        f.write(html)
    print("Generated benchmark report: {}".format(output_file))
