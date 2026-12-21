class Tally {
    public static void main(String[] args) {
        if (!ExeWizSdk.savePath("tally").getFileName().toString().equals("slot-tally.txt"))
            System.exit(2);
        try { ExeWizSdk.savePath("../escape"); System.exit(2); }
        catch (IllegalArgumentException expected) {}
        int n = Integer.parseInt(args[0]);
        switch (args[1]) {
            case "add": System.out.println(Math.min(999, n + 1)); break;
            case "undo": System.out.println(Math.max(0, n - 1)); break;
            case "reset": System.out.println(0); break;
            default: System.exit(2);
        }
    }
}
