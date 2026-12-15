fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=assets/exewiz.ico");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows")
        || std::env::var_os("CARGO_FEATURE_DESKTOP").is_none()
    {
        return;
    }
    winresource::WindowsResource::new()
        .set_icon("assets/exewiz.ico")
        .set("ProductName", "ExeWiz")
        .set("FileDescription", "ExeWiz launcher")
        .set("OriginalFilename", "ExeWiz.exe")
        .set("CompanyName", "BatchRouter")
        .compile_for("ExeWiz")
        .expect("compile ExeWiz Windows resources");
}
