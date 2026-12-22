# Orbit Lab for Java

Use JDK 21, Maven and a desktop with OpenGL 3.3. The project pins JOGL and GlueGen to 2.6.0. From this directory on Linux or macOS, build and run with these commands.

```sh
mvn test-compile dependency:copy-dependencies
java -cp 'target/classes:target/test-classes:target/dependency/*' SceneTest
java -cp 'target/classes:target/dependency/*' Main
```

On Windows use semicolons between classpath entries. Keep the classes, resources and dependencies together. The JVM loads the PNG, limit and shader sources from the classpath.

Right adds, Left undoes and R resets. Escape closes the window. **Run all tests** records a six-second cycle and checks the counter, motion formulas, OpenGL pixel changes and the rendered image buffer. The window shows the renderer and frame intervals. Mesa llvmpipe is software rendering. Audio and device tests are outside this run.
