import matplotlib.pyplot as plt
from db_operations import generate_report

def create_chart():
    report = generate_report()
    if report:  # Only create if there's data
        plt.bar(report.keys(), report.values())
        plt.title('Late Counts by User')
        plt.xlabel('User ID')
        plt.ylabel('Late Count')
        plt.savefig('chart.png')  # Changed from 'static/chart.png' to 'chart.png'
        plt.show()  # Shows the chart on screen
    else:
        print("No data for chart")

if __name__ == '__main__':
    create_chart()