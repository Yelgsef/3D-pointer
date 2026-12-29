using System;
using RosMessageTypes.BuiltinInterfaces;

public static class RosTimeUtility
{
    public static TimeMsg ToRosTime(DateTime utcTime)
    {
        long ticks = utcTime.Ticks - DateTime.UnixEpoch.Ticks;
        return new TimeMsg(
            (int)(ticks / TimeSpan.TicksPerSecond),
            (uint)((ticks % TimeSpan.TicksPerSecond) * 100L));
    }

    public static TimeMsg UtcNow()
    {
        return ToRosTime(DateTime.UtcNow);
    }
}
