checkfree fn h_provider(v_x: i32) -> i32 {
    return ((v_x * (3)) - (7));
}

checkfree fn h_caller(v_x: i32) -> i32 {
    return (h_provider((v_x + (1))) + (11));
}
