"""Run from VS Code after the core EVAnalytics pipeline."""
import forecast, fault, evaluate, publish
if __name__=='__main__':
    forecast.run()
    fault.run()
    evaluate.run()
    publish.run()
