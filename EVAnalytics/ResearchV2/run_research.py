"""Run the research experiments after EVAnalytics/run.py."""

import forecast
import fault
import evaluate
import publish


if __name__ == "__main__":
    forecast.run()
    fault.run()
    evaluate.run()
    publish.run()
