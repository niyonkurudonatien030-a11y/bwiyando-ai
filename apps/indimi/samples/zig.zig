const std = @import("std");

pub fn main() void {
    var total: u32 = 0;
    std.debug.print("Muraho!\n", .{});
    var n: u32 = 1;
    while (n <= 5) : (n += 1) {
        const square = n * n;
        std.debug.print("{d}\n", .{square});
        total += square;
    }
    std.debug.print("Sum: {d}\n", .{total});
}
